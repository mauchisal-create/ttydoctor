import pytest

from ttydoctor.checks import diagnose
from ttydoctor.cli import FlapDetector, main
from ttydoctor.model import Device, Holder, Interface, Port, Snapshot
from ttydoctor.render import Renderer


def board(**port):
    return Device("1-2", "1a86", "7523",
                  interfaces=[Interface("00", "ff", "01", "02", "ch341", ["ch341"])],
                  ports=[Port("ttyUSB0", **port)])


@pytest.mark.parametrize("kernel, distro, like, package", [
    ("6.8.0-51-generic", "ubuntu", ["debian"], "install linux-modules-extra-"),
    ("6.17.0-42-generic", "linuxmint", ["ubuntu", "debian"],
     "install linux-modules-extra-"),
    ("7.0.0-44-generic", "linuxmint", ["ubuntu", "debian"],
     "--reinstall linux-modules-$"),
    ("7.0.0-1014-aws", "ubuntu", ["debian"], "--reinstall linux-modules-$"),
    ("6.9.3-76060903-generic", "pop", ["ubuntu", "debian"], None),
    ("6.1.0-28-amd64", "linuxmint", ["debian"], None),  # Mint Debian Edition
    ("6.12.1-arch1-1", "arch", [], None),
])
def test_package_with_the_missing_driver(kernel, distro, like, package):
    dev = Device("1-2", "1a86", "7523",
                 interfaces=[Interface("00", "ff", "01", "02")])
    (finding,) = diagnose(Snapshot(kernel=kernel, distro=distro,
                                   distro_like=like, devices=[dev]))
    assert finding.code == "NO_DRIVER"
    if package:
        assert package in finding.fix[0]
    else:
        assert finding.fix == []
        assert "distribution" in finding.then


def test_never_suggests_joining_the_root_group():
    snap = Snapshot(devices=[board(can_access=False, group="root",
                                   group_in_account=False)])
    (finding,) = diagnose(snap)
    assert finding.code == "PERMISSION"
    assert not any("usermod" in c for c in finding.fix)
    assert any("uaccess" in c for c in finding.fix)


def test_brltty_running_is_not_enough_to_blame_it():
    snap = Snapshot(brltty_running=True, devices=[board()])
    assert diagnose(snap) == []


def test_claimed_by_an_unknown_program_does_not_blame_brltty():
    dev = Device("1-2", "1a86", "7523",
                 interfaces=[Interface("00", "ff", "01", "02", "usbfs", ["ch341"])])
    assert [f.code for f in diagnose(Snapshot(devices=[dev]))] == ["CLAIMED"]


def test_unrelated_usb_devices_are_ignored():
    mouse = Device("1-3", "046d", "c077",
                   interfaces=[Interface("00", "03", "01", "02", "usbhid")])
    assert [f.code for f in diagnose(Snapshot(devices=[mouse, board()]))] == []


def test_control_characters_from_the_device_are_removed():
    dev = Device("1-2", "dead", "beef", product="evil\x1b[2Jname",
                 ports=[Port("ttyACM0")])
    snap = Snapshot(devices=[dev])
    assert "\x1b" not in Renderer(color=False).report(snap, diagnose(snap))


def test_a_busy_port_is_not_reported_as_fine():
    snap = Snapshot(devices=[board(holders=[Holder(7, "picocom")])])
    text = Renderer(color=False).report(snap, diagnose(snap))
    assert "! /dev/ttyUSB0" in text
    assert "✓" not in text
    assert "No blocking problems" not in text


def test_flapping_needs_three_drops_in_the_window():
    flaps = FlapDetector()
    assert [flaps.dropped("1-2", t) for t in (0, 5, 10)] == [False, False, True]
    slow = FlapDetector()
    assert not any(slow.dropped("1-2", t) for t in (0, 20, 40, 60))


def test_exit_codes(tmp_path, capsys):
    import json
    good, bad, junk = (tmp_path / n for n in ("good", "bad", "junk"))
    good.write_text(json.dumps(Snapshot(devices=[board()]).to_dict()))
    bad.write_text(json.dumps(Snapshot().to_dict()))
    junk.write_text("[1]")
    assert main(["--from", str(good)]) == 0
    assert main(["--from", str(bad), "--json"]) == 1
    assert main(["--from", str(junk)]) == 2
