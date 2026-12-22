from ttydoctor.checks import diagnose
from ttydoctor.cli import FlapDetector, main
from ttydoctor.model import Device, Interface, Port, Snapshot
from ttydoctor.render import Renderer


def board(**port):
    return Device("1-2", "1a86", "7523",
                  interfaces=[Interface("00", "ff", "01", "02", "ch341", ["ch341"])],
                  ports=[Port("ttyUSB0", **port)])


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
