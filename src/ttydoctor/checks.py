"""The diagnosis: pure functions from a Snapshot to a list of Findings.

To add a check, write a function that yields Findings, add it to
DEVICE_CHECKS or PORT_CHECKS, and add a case file in cases/.
"""

import os
import re
from typing import Iterator, List, Optional

from .model import Device, Finding, Interface, Port, Snapshot
from .usbids import BOOTLOADERS, SERIAL_CHIPS

RELOAD_UDEV = "sudo udevadm control --reload"
SEVERITIES = ("error", "warning", "note")


def chip_module(device: Device) -> Optional[str]:
    chip = SERIAL_CHIPS.get((device.vid, device.pid))
    return chip[1] if chip else None


def describe(device: Device) -> str:
    key = (device.vid, device.pid)
    if key in SERIAL_CHIPS:
        return SERIAL_CHIPS[key][0]
    if key in BOOTLOADERS:
        return BOOTLOADERS[key]
    text = f"{device.manufacturer} {device.product}".strip()
    return text or "USB serial device"


def _is_serial_interface(device: Device, iface: Interface) -> bool:
    if iface.cls == "02" and iface.subclass == "02":  # CDC ACM
        return True
    # Vendor-specific interface of a known adapter, or one a serial module wants
    return iface.cls == "ff" and bool(
        iface.modules or chip_module(device) not in (None, "cdc_acm"))


def serial_devices(snapshot: Snapshot) -> List[Device]:
    return [d for d in snapshot.devices
            if d.ports or (d.vid, d.pid) in BOOTLOADERS
            or (d.vid, d.pid) in SERIAL_CHIPS
            or any(_is_serial_interface(d, i) for i in d.interfaces)]


# --- Device checks: the device is plugged in, but is there a port? ----------

def check_bootloader(snap: Snapshot, dev: Device) -> Iterator[Finding]:
    if (dev.vid, dev.pid) in BOOTLOADERS and not dev.ports:
        yield Finding(
            "BOOTLOADER", "note", "The board is waiting for new firmware",
            "In this mode it has no serial port, and that is normal.",
            then="Flash it, or press reset to run the program it already has.")


def _brltty_fix(files: List[str]) -> List[str]:
    commands = []
    for path in files:
        if path.startswith("/etc/"):
            commands.append(f"sudo mv {path} {path}.disabled")
        else:
            commands.append(
                f"sudo ln -s /dev/null /etc/udev/rules.d/{os.path.basename(path)}")
    return commands + [RELOAD_UDEV, "sudo systemctl stop 'brltty*'"]


def check_claimed(snap: Snapshot, dev: Device) -> Iterator[Finding]:
    """A program took the USB device away from the kernel's serial driver."""
    if dev.ports or not any(i.driver == "usbfs" and _is_serial_interface(dev, i)
                            for i in dev.interfaces):
        return
    if snap.brltty_running and dev.brltty_rules:
        yield Finding(
            "BRLTTY", "error", "brltty took your board",
            "brltty drives braille displays. Some displays use the same USB chip "
            f"({dev.id}) as your board, so it grabbed the board by mistake and "
            "the serial port disappeared.",
            caution="Do not do this if someone uses a braille display on this computer. "
            "It stops brltty from starting when a USB display is connected.",
            fix=_brltty_fix(dev.brltty_rules),
            then="Unplug the board and plug it in again.")
    else:
        yield Finding(
            "CLAIMED", "error", "Another program is using the USB device directly",
            "It detached the kernel's serial driver, so there is no serial port. "
            "Virtual machines, OpenOCD and vendor tools do this.",
            then="Close that program, then unplug the board and plug it in again.")


def _ubuntu_driver_fix(snap: Snapshot) -> List[str]:
    """Command that installs the serial drivers of an official Ubuntu kernel.

    Up to 6.17 they come in linux-modules-extra. From 7.0 on that package does
    not exist and linux-modules has them. Kernels from other sources, such as
    Pop!_OS (6.9.3-76060903-generic), have neither, so suggest nothing.
    """
    kernel = re.fullmatch(r"(\d+)\.\d+\.\d+-\d{1,4}-[a-z][a-z0-9-]*", snap.kernel)
    if not kernel or "ubuntu" not in [snap.distro, *snap.distro_like]:
        return []
    if int(kernel[1]) >= 7:
        return ["sudo apt install --reinstall linux-modules-$(uname -r)"]
    return ["sudo apt install linux-modules-extra-$(uname -r)"]


def check_driver(snap: Snapshot, dev: Device) -> Iterator[Finding]:
    if dev.ports or snap.is_container:
        return
    idle = [i for i in dev.interfaces
            if i.driver is None and _is_serial_interface(dev, i)]
    if not idle:
        return
    wanted = next((m for i in idle for m in i.modules), None)
    module = wanted or chip_module(dev) or "cdc_acm"
    if module in snap.builtin_modules:
        yield Finding(
            "UNBOUND", "error", "The driver did not take the device",
            f"{module} is built into your kernel, yet nothing drives {dev.id}.",
            then="Unplug the board and plug it in again. If it stays like this, "
                 "look for errors with: sudo dmesg | tail -30")
    elif not snap.has_modules_dir:
        yield Finding(
            "REBOOT", "error", "Restart your computer",
            f"The drivers for the running kernel ({snap.kernel}) are not on disk. "
            "This usually means a system update replaced the kernel, and the "
            f"{module} driver cannot load until you restart.",
            fix=["sudo reboot"])
    elif module in snap.blacklisted_modules:
        yield Finding(
            "BLACKLISTED", "error", f"The {module} driver is blocked",
            "A 'blacklist' line in the modprobe configuration stops it from "
            "loading on its own.",
            fix=[f"grep -rs 'blacklist.*{module.replace('_', '[_-]')}' "
             "/etc/modprobe.d /usr/lib/modprobe.d /lib/modprobe.d"],
            then="Remove or comment out that line, then plug the board in again.")
    elif wanted:
        yield Finding(
            "NOT_LOADED", "error", f"The {module} driver is not loaded",
            "Your kernel has the driver, but it did not load by itself.",
            fix=[f"sudo modprobe {module}"],
            then="Unplug the board and plug it in again.")
    else:
        fix = _ubuntu_driver_fix(snap)
        yield Finding(
            "NO_DRIVER", "error", f"Your kernel does not include {module}",
            f"{dev.id} needs the {module} driver, and it is not installed for "
            f"kernel {snap.kernel}.",
            fix=fix,
            then="Unplug the board and plug it in again." if fix else
            "Install your distribution's full kernel or extra modules package.")


def check_modemmanager(snap: Snapshot, dev: Device) -> Iterator[Finding]:
    # With its strict filter policy it only probes ports that say they understand
    # modem commands (class 02, subclass 02, protocol 01). Report only those, to
    # avoid false alarms.
    if not (snap.modemmanager_running and dev.ports and not dev.mm_ignored):
        return
    if any((i.cls, i.subclass, i.protocol) == ("02", "02", "01")
           for i in dev.interfaces):
        rule = (f'ATTRS{{idVendor}}=="{dev.vid}", ATTRS{{idProduct}}=="{dev.pid}", '
                'ENV{ID_MM_DEVICE_IGNORE}="1"')
        yield Finding(
            "MODEMMANAGER", "note", "ModemManager may probe this port",
            "It can send modem commands to the board just after you plug it in. "
            "You only need this if uploads fail at random or the port is busy "
            "for a few seconds.",
            fix=[f"echo '{rule}' | sudo tee /etc/udev/rules.d/"
             f"60-ttydoctor-mm-{dev.vid}-{dev.pid}.rules", RELOAD_UDEV],
            then="Unplug the board and plug it in again.")


# --- Port checks: there is a port, but can you use it? ----------------------

def check_node(snap: Snapshot, dev: Device, port: Port) -> Iterator[Finding]:
    if port.node_exists:
        return
    if snap.is_container:
        yield Finding(
            "CONTAINER", "error", "The container cannot see the port",
            f"The host has /dev/{port.name}, but it was not shared with this "
            "container.",
            fix=[f"docker run --device=/dev/{port.name} ..."],
            then="Start the container again with that option (podman uses the same).")
    else:
        yield Finding(
            "NO_NODE", "error", f"/dev/{port.name} is missing",
            "The kernel has the port, but its file in /dev was not created.",
            fix=["sudo udevadm trigger --subsystem-match=tty"])


def check_permission(snap: Snapshot, dev: Device, port: Port) -> Iterator[Finding]:
    if not port.node_exists or port.can_access:
        return
    if port.group == "root" or not port.group_rw:
        # Never suggest joining the root group.
        rule = (f'SUBSYSTEM=="tty", ATTRS{{idVendor}}=="{dev.vid}", '
                f'ATTRS{{idProduct}}=="{dev.pid}", TAG+="uaccess"')
        yield Finding(
            "PERMISSION", "error", "You do not have permission to use the port",
            f"/dev/{port.name} can only be used by root on this system. This rule "
            "gives access to whoever is sitting at the computer.",
            fix=[f"echo '{rule}' | sudo tee /etc/udev/rules.d/"
             f"70-ttydoctor-{dev.vid}-{dev.pid}.rules", RELOAD_UDEV],
            then="Unplug the board and plug it in again.")
    elif port.group_in_account and not port.group_in_session:
        yield Finding(
            "RELOGIN", "error", "Log out and log in again",
            f"You are already in the '{port.group}' group, but this session "
            "started before you were added, so it does not know yet.",
            then="Log out of the whole desktop, not just the terminal. If it "
                 "stays the same, restart the computer.")
    else:
        yield Finding(
            "PERMISSION", "error", "You do not have permission to use the port",
            f"/dev/{port.name} belongs to the '{port.group}' group and your user "
            "is not in it.",
            fix=[f"sudo usermod -aG {port.group} $USER"],
            then="Log out of the whole desktop and log in again.")


def check_busy(snap: Snapshot, dev: Device, port: Port) -> Iterator[Finding]:
    if port.holders:
        who = ", ".join(f"{h.name} (PID {h.pid})" for h in port.holders)
        yield Finding(
            "BUSY", "warning", f"The port is open in {who}",
            "Two programs reading the same port steal each other's data, and "
            "uploads usually fail.",
            then="Close it there first, for example the serial monitor.")


def check_twins(snap: Snapshot, dev: Device, port: Port) -> Iterator[Finding]:
    ports = [p for d in snap.devices for p in d.ports]
    if len(ports) > 1 and port is ports[0] and any(p.has_by_id for p in ports):
        yield Finding(
            "STABLE_NAME", "note", "Port numbers can swap",
            "With several ports, ttyUSB0 may become ttyUSB1 after a restart. "
            "The names in this folder identify the device itself.",
            fix=["ls -l /dev/serial/by-id/"])


DEVICE_CHECKS = (check_bootloader, check_claimed, check_driver, check_modemmanager)
PORT_CHECKS = (check_node, check_permission, check_busy, check_twins)


def check_nothing_found(snap: Snapshot) -> Iterator[Finding]:
    if serial_devices(snap):
        return
    if snap.is_wsl:
        yield Finding(
            "WSL", "error", "Windows has not shared the USB device with WSL",
            "WSL does not see USB devices until you attach them. Install "
            "usbipd-win on Windows, then run these in PowerShell. 'bind' needs "
            "an administrator window.",
            fix=["usbipd list", "usbipd bind --busid <BUSID>",
             "usbipd attach --wsl --busid <BUSID>"])
    else:
        yield Finding(
            "NOTHING", "error", "No USB serial device is connected",
            "Linux does not see one at all, so this is not a driver or "
            "permission problem. A common cause is a USB cable that only "
            "charges and has no data wires.",
            fix=["ttydoctor watch"],
            then="Then plug the board in. If nothing shows up, try another cable, "
            "another USB port, and no hub.")


def diagnose(snap: Snapshot) -> List[Finding]:
    findings = list(check_nothing_found(snap))
    for dev in serial_devices(snap):
        for device_check in DEVICE_CHECKS:
            for finding in device_check(snap, dev):
                finding.subject = (f"/dev/{dev.ports[0].name}" if dev.ports
                                   else f"USB {dev.id}")
                findings.append(finding)
        for port in dev.ports:
            for port_check in PORT_CHECKS:
                for finding in port_check(snap, dev, port):
                    finding.subject = f"/dev/{port.name}"
                    findings.append(finding)
    if snap.is_root and any(d.ports for d in snap.devices):
        findings.append(Finding(
            "ROOT", "note", "You ran this as root",
            "root can open every port, so permission problems are hidden. Run "
            "it again without sudo to check them."))
    return sorted(findings, key=lambda f: SEVERITIES.index(f.severity))
