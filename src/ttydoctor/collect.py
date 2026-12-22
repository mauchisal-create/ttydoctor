"""Read the state of the machine from /sys, /proc, /dev and /etc.

Nothing here opens a serial port: opening one toggles DTR/RTS and resets many
boards. Nothing here writes, either.
"""

import os
import re
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Dict, List, Optional

from .model import Device, Holder, Interface, Port, Snapshot
from .usbids import SERIAL_MODULES

# From lowest to highest priority: a later file replaces one of the same name.
UDEV_RULE_DIRS = ("lib/udev/rules.d", "usr/lib/udev/rules.d",
                  "run/udev/rules.d", "etc/udev/rules.d")
MODPROBE_DIRS = ("lib/modprobe.d", "usr/lib/modprobe.d",
                 "run/modprobe.d", "etc/modprobe.d")


def _read(path: Path) -> str:
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def _listdir(path: Path) -> List[Path]:
    try:
        return sorted(path.iterdir())
    except OSError:
        return []


def _link_name(path: Path) -> Optional[str]:
    try:
        return os.path.basename(os.readlink(path))
    except OSError:
        return None


def _module(name: str) -> str:
    return name.replace("-", "_")


def _effective_files(root: Path, dirs, suffix: str) -> List[Path]:
    """Config files after applying the 'same name overrides' rule."""
    found: Dict[str, Path] = {}
    for directory in dirs:
        for path in _listdir(root / directory):
            if path.name.endswith(suffix):
                found[path.name] = path
    return [found[name] for name in sorted(found)]


def _processes(root: Path) -> Dict[int, str]:
    result = {}
    for entry in _listdir(root / "proc"):
        if entry.name.isdigit():
            name = _read(entry / "comm")
            if name:
                result[int(entry.name)] = name
    return result


def _open_ports(root: Path, processes: Dict[int, str]) -> Dict[str, List[Holder]]:
    """Map /dev/ttyX to the processes that have it open.

    Without root, only the current user's processes are visible.
    """
    result: Dict[str, List[Holder]] = {}
    for pid, name in processes.items():
        targets = set()
        try:
            fds = list(os.scandir(root / "proc" / str(pid) / "fd"))
        except OSError:
            continue
        for fd in fds:
            try:
                targets.add(os.readlink(fd.path))
            except OSError:
                pass
        for target in targets:
            if target.startswith("/dev/tty"):
                result.setdefault(target, []).append(Holder(pid, name))
    return result


def _matching_modules(modalias: str, aliases: List[tuple]) -> List[str]:
    found = []
    for pattern, module in aliases:
        if module not in found and fnmatchcase(modalias, pattern):
            found.append(module)
    return found


def _load_aliases(modules_dir: Path) -> List[tuple]:
    aliases = []
    for line in _read(modules_dir / "modules.alias").splitlines():
        if line.startswith("alias usb:"):
            parts = line.split()
            if len(parts) == 3 and _module(parts[2]) in SERIAL_MODULES:
                aliases.append((parts[1], _module(parts[2])))
    return aliases


def _brltty_rules(root: Path) -> List[tuple]:
    rules = []
    for path in _effective_files(root, UDEV_RULE_DIRS, ".rules"):
        if "brltty" in path.name:
            lines = [line.lower() for line in _read(path).splitlines()
                     if not line.lstrip().startswith("#")]
            rules.append(("/" + str(path.relative_to(root)), lines))
    return rules


def _rule_matches(lines: List[str], vid: str, pid: str) -> bool:
    """True if a rule names the device by ID and by nothing narrower.

    Some rules also require a manufacturer or product string. Those only match
    real braille displays, so they must not be reported.
    """
    for line in lines:
        if re.search(r"attrs?\{(manufacturer|product)\}", line):
            continue
        if f'env{{product}}=="{vid.lstrip("0")}/{pid.lstrip("0")}/' in line:
            return True
        if re.search(r'idvendor\}=="%s"' % vid, line) and \
                re.search(r'idproduct\}=="%s"' % pid, line):
            return True
    return False


def _mm_ignored(root: Path, device_dir: Path) -> bool:
    number = _read(device_dir / "dev")
    if not number:
        return False
    data = _read(root / "run/udev/data" / f"c{number}")
    return "ID_MM_DEVICE_IGNORE=1" in data


def _user_groups() -> set:
    """Group IDs of the account, which can be newer than the login session."""
    import pwd

    try:
        entry = pwd.getpwuid(os.getuid())
        return set(os.getgrouplist(entry.pw_name, entry.pw_gid))
    except (KeyError, OSError):
        return set(os.getgroups())


def _collect_port(root: Path, name: str, by_id: set,
                  open_ports: Dict[str, List[Holder]]) -> Port:
    import grp

    node = root / "dev" / name
    port = Port(name=name, has_by_id=name in by_id,
                holders=open_ports.get(f"/dev/{name}", []))
    try:
        info = node.stat()
    except OSError:
        port.node_exists = False
        port.can_access = False
        return port
    try:
        port.group = grp.getgrgid(info.st_gid).gr_name
    except KeyError:
        port.group = str(info.st_gid)
    port.group_rw = (info.st_mode & 0o060) == 0o060
    port.can_access = os.access(node, os.R_OK | os.W_OK)
    port.group_in_account = info.st_gid in _user_groups()
    port.group_in_session = info.st_gid in set(os.getgroups()) | {os.getegid()}
    return port


def _tty_ports(root: Path) -> Dict[str, List[str]]:
    """Map a USB bus ID such as "1-2" to its tty names."""
    result: Dict[str, List[str]] = {}
    for tty in _listdir(root / "sys/class/tty"):
        if not (tty / "device").exists():
            continue
        current = (tty / "device").resolve()
        while current != current.parent:
            if (current / "idVendor").exists():
                result.setdefault(current.name, []).append(tty.name)
                break
            current = current.parent
    return result


def usb_ids(root: Path = Path("/")) -> Dict[str, str]:
    """Cheap listing of what is plugged in: bus ID -> "vid:pid"."""
    result = {}
    for path in _listdir(root / "sys/bus/usb/devices"):
        vid, pid = _read(path / "idVendor"), _read(path / "idProduct")
        if vid and pid and _read(path / "bDeviceClass") != "09":  # 09 = hub
            result[path.name] = f"{vid}:{pid}"
    return result


def collect(root: Path = Path("/")) -> Snapshot:
    root = Path(root).resolve()
    kernel = _read(root / "proc/sys/kernel/osrelease")
    modules_dir = root / "lib/modules" / kernel
    processes = _processes(root)
    names = set(processes.values())

    distro, distro_like = "", []
    for line in _read(root / "etc/os-release").splitlines():
        if line.startswith("ID="):
            distro = line[3:].strip('"')
        elif line.startswith("ID_LIKE="):
            distro_like = line[8:].strip('"').split()

    builtin = []
    for line in _read(modules_dir / "modules.builtin").splitlines():
        module = _module(os.path.basename(line).split(".ko")[0])
        if module in SERIAL_MODULES:
            builtin.append(module)

    blacklisted = set()
    for path in _effective_files(root, MODPROBE_DIRS, ".conf"):
        for line in _read(path).splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "blacklist":
                blacklisted.add(_module(parts[1]))

    snapshot = Snapshot(
        kernel=kernel,
        distro=distro,
        distro_like=distro_like,
        is_root=os.geteuid() == 0,
        is_wsl="microsoft" in kernel.lower(),
        is_container=(root / ".dockerenv").exists()
        or (root / "run/.containerenv").exists(),
        has_modules_dir=modules_dir.is_dir(),
        builtin_modules=sorted(builtin),
        blacklisted_modules=sorted(blacklisted & SERIAL_MODULES),
        brltty_running="brltty" in names,
        modemmanager_running="ModemManager" in names,
    )

    aliases = _load_aliases(modules_dir)
    brltty = _brltty_rules(root)
    ttys = _tty_ports(root)
    open_ports = _open_ports(root, processes)
    by_id = {_link_name(link) for link in _listdir(root / "dev/serial/by-id")}

    usb = root / "sys/bus/usb/devices"
    for busid, ids in usb_ids(root).items():
        vid, pid = ids.split(":")
        path = usb / busid
        device = Device(
            busid=busid, vid=vid, pid=pid,
            manufacturer=_read(path / "manufacturer"),
            product=_read(path / "product"),
            brltty_rules=[f for f, lines in brltty if _rule_matches(lines, vid, pid)],
            mm_ignored=_mm_ignored(root, path),
        )
        for iface in _listdir(usb):
            if not iface.name.startswith(busid + ":"):
                continue
            device.interfaces.append(Interface(
                number=_read(iface / "bInterfaceNumber"),
                cls=_read(iface / "bInterfaceClass"),
                subclass=_read(iface / "bInterfaceSubClass"),
                protocol=_read(iface / "bInterfaceProtocol"),
                driver=_link_name(iface / "driver"),
                modules=_matching_modules(_read(iface / "modalias"), aliases),
            ))
        device.ports = [_collect_port(root, tty, by_id, open_ports)
                        for tty in ttys.get(busid, [])]
        snapshot.devices.append(device)
    return snapshot
