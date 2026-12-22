"""Rebuild the starter files in cases/. Real cases can be added by hand."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ttydoctor.model import Device, Holder, Interface, Port, Snapshot  # noqa: E402

BASE = dict(kernel="6.8.0-51-generic", distro="ubuntu")


def ch340(driver="ch341", ports=(), modules=("ch341",), **extra):
    return Device("1-2", "1a86", "7523", "QinHeng Electronics", "USB Serial",
                  [Interface("00", "ff", "01", "02", driver, list(modules))],
                  list(ports), **extra)


def esp32s3(ports=(), **extra):
    return Device("1-3", "303a", "1001", "Espressif",
                  "USB JTAG/serial debug unit",
                  [Interface("00", "02", "02", "01", "cdc_acm", ["cdc_acm"]),
                   Interface("01", "0a", "02", "00", "cdc_acm", []),
                   Interface("02", "ff", "ff", "01", None, [])],
                  list(ports), **extra)


MINT = dict(kernel="7.0.0-44-generic", distro="linuxmint",
            distro_like=["ubuntu", "debian"])
NO_GROUP = dict(can_access=False, group_in_account=False, group_in_session=False)
CASES = {
    "healthy": (Snapshot(devices=[esp32s3([Port("ttyACM0")])], **BASE), []),
    "brltty": (Snapshot(brltty_running=True, devices=[ch340(
        "usbfs", brltty_rules=["/usr/lib/udev/rules.d/85-brltty.rules"])],
        **BASE), ["BRLTTY"]),
    "permission": (Snapshot(devices=[ch340(ports=[Port("ttyUSB0", **NO_GROUP)])],
                            **BASE), ["PERMISSION"]),
    "permission-arch": (Snapshot(kernel="6.12.1-arch1-1", distro="arch", devices=[
        ch340(ports=[Port("ttyUSB0", group="uucp", **NO_GROUP)])]), ["PERMISSION"]),
    "relogin": (Snapshot(devices=[ch340(ports=[Port(
        "ttyUSB0", can_access=False, group_in_session=False)])], **BASE),
        ["RELOGIN"]),
    "busy": (Snapshot(devices=[ch340(ports=[Port(
        "ttyUSB0", holders=[Holder(4242, "picocom")])])], **BASE), ["BUSY"]),
    "kernel-updated": (Snapshot(kernel="6.12.1-arch1-1", distro="arch",
                                has_modules_dir=False,
                                devices=[ch340(None, modules=())]), ["REBOOT"]),
    "driver-missing": (Snapshot(devices=[ch340(None, modules=())], **BASE),
                       ["NO_DRIVER"]),
    "driver-missing-mint": (Snapshot(devices=[ch340(None, modules=())], **MINT),
                            ["NO_DRIVER"]),
    # Seen on a real laptop: PlatformIO's udev rules already tell ModemManager
    # to skip the board, so there must be no false alarm.
    "modemmanager-ignored": (Snapshot(modemmanager_running=True, devices=[
        esp32s3([Port("ttyACM0")], mm_ignored=True)], **MINT), []),
    "modemmanager": (Snapshot(modemmanager_running=True,
                              devices=[esp32s3([Port("ttyACM0")])], **BASE),
                     ["MODEMMANAGER"]),
    "container": (Snapshot(is_container=True, has_modules_dir=False, devices=[
        ch340(ports=[Port("ttyUSB0", node_exists=False, can_access=False)])],
        **BASE), ["CONTAINER"]),
    "wsl": (Snapshot(kernel="5.15.167.4-microsoft-standard-WSL2",
                     distro="ubuntu", is_wsl=True), ["WSL"]),
    "nothing-connected": (Snapshot(**BASE), ["NOTHING"]),
    "pico-bootsel": (Snapshot(devices=[Device(
        "1-4", "2e8a", "0003", "Raspberry Pi", "RP2 Boot",
        [Interface("00", "08", "06", "50", "usb-storage", [])])], **BASE),
        ["BOOTLOADER"]),
    "two-boards": (Snapshot(devices=[
        ch340(ports=[Port("ttyUSB0", **NO_GROUP)]),
        esp32s3([Port("ttyACM0", holders=[Holder(4242, "python3")])])], **BASE),
        ["PERMISSION", "BUSY", "STABLE_NAME"]),
}

(ROOT / "cases/expected").mkdir(parents=True, exist_ok=True)
for name, (snapshot, codes) in CASES.items():
    (ROOT / f"cases/{name}.json").write_text(
        json.dumps(snapshot.to_dict(), indent=2) + "\n")
    (ROOT / f"cases/expected/{name}.json").write_text(json.dumps(codes) + "\n")
