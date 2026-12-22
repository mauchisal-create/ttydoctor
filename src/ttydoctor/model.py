from dataclasses import asdict, dataclass, field
from typing import List, Optional


@dataclass
class Holder:
    pid: int
    name: str


@dataclass
class Port:
    name: str
    node_exists: bool = True
    can_access: bool = True
    group: str = "dialout"
    group_rw: bool = True
    group_in_account: bool = True
    group_in_session: bool = True
    holders: List[Holder] = field(default_factory=list)
    has_by_id: bool = True


@dataclass
class Interface:
    number: str
    cls: str
    subclass: str
    protocol: str
    driver: Optional[str] = None
    modules: List[str] = field(default_factory=list)


@dataclass
class Device:
    busid: str
    vid: str
    pid: str
    manufacturer: str = ""
    product: str = ""
    interfaces: List[Interface] = field(default_factory=list)
    ports: List[Port] = field(default_factory=list)
    brltty_rules: List[str] = field(default_factory=list)
    mm_ignored: bool = False

    @property
    def id(self) -> str:
        return f"{self.vid}:{self.pid}"


@dataclass
class Snapshot:
    kernel: str = ""
    distro: str = ""
    distro_like: List[str] = field(default_factory=list)
    is_root: bool = False
    is_wsl: bool = False
    is_container: bool = False
    has_modules_dir: bool = True
    builtin_modules: List[str] = field(default_factory=list)
    blacklisted_modules: List[str] = field(default_factory=list)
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
    severity: str
    title: str
    why: str
    caution: str = ""
    fix: List[str] = field(default_factory=list)
    then: str = ""
    subject: str = ""
