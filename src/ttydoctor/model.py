"""Plain data describing the state of the machine.

Collecting (collect.py) and diagnosing (checks.py) are kept apart on purpose:
a Snapshot can be saved as JSON, so any bug can be reproduced without the
hardware. A Snapshot never holds user names, host names or serial numbers.
"""

from dataclasses import asdict, dataclass, field
from typing import List, Optional


@dataclass
class Holder:
    """A process that has the port open."""

    pid: int
    name: str


@dataclass
class Port:
    name: str  # ttyUSB0
    node_exists: bool = True  # /dev/ttyUSB0 is there
    can_access: bool = True  # current process may read and write it
    group: str = "dialout"
    group_rw: bool = True  # the group has read and write permission
    group_in_account: bool = True  # the user belongs to the group
    group_in_session: bool = True  # ...and this login session knows it
    holders: List[Holder] = field(default_factory=list)
    has_by_id: bool = True  # /dev/serial/by-id has a link to it


@dataclass
class Interface:
    number: str  # "00"
    cls: str  # "ff", "02"...
    subclass: str
    protocol: str
    driver: Optional[str] = None  # driver bound right now
    modules: List[str] = field(default_factory=list)  # modules that could drive it


@dataclass
class Device:
    busid: str  # "1-2"
    vid: str
    pid: str
    manufacturer: str = ""
    product: str = ""
    interfaces: List[Interface] = field(default_factory=list)
    ports: List[Port] = field(default_factory=list)
    brltty_rules: List[str] = field(default_factory=list)  # udev files that match it
    mm_ignored: bool = False  # udev tells ModemManager to skip it

    @property
    def id(self) -> str:
        return f"{self.vid}:{self.pid}"


@dataclass
class Snapshot:
    kernel: str = ""
    distro: str = ""
    distro_like: List[str] = field(default_factory=list)  # Mint: ubuntu, debian
    is_root: bool = False
    is_wsl: bool = False
    is_container: bool = False
    has_modules_dir: bool = True  # /lib/modules/<running kernel> exists
    builtin_modules: List[str] = field(default_factory=list)  # serial ones only
    blacklisted_modules: List[str] = field(default_factory=list)  # serial ones only
    brltty_running: bool = False
    modemmanager_running: bool = False
    devices: List[Device] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Snapshot":
        data = dict(data)
        devices = []
        for raw in data.pop("devices", []):
            raw = dict(raw)
            interfaces = [Interface(**i) for i in raw.pop("interfaces", [])]
            ports = []
            for raw_port in raw.pop("ports", []):
                raw_port = dict(raw_port)
                holders = [Holder(**h) for h in raw_port.pop("holders", [])]
                ports.append(Port(holders=holders, **raw_port))
            devices.append(Device(interfaces=interfaces, ports=ports, **raw))
        return cls(devices=devices, **data)


@dataclass
class Finding:
    code: str
    severity: str  # "error", "warning" or "note"
    title: str
    why: str
    caution: str = ""  # shown before the commands
    fix: List[str] = field(default_factory=list)  # shell commands
    then: str = ""  # what to do after the commands
    subject: str = ""  # port or device it is about
