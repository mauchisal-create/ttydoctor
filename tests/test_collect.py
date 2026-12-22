"""Run the collector against a fake /sys, /proc, /dev and /etc."""

import os

import pytest

from ttydoctor.checks import diagnose
from ttydoctor.collect import collect, usb_ids

KERNEL = "6.8.0-51-generic"
CH340 = "usb:v1A86p7523d0264dcFFdsc00dp00icFFisc01ip02in00"


def write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n")


def link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(target)


@pytest.fixture
def root(tmp_path):
    """A computer with a CH340 plugged in and no driver bound yet."""
    write(tmp_path / "proc/sys/kernel/osrelease", KERNEL)
    write(tmp_path / "etc/os-release", 'NAME="Ubuntu"\nID=ubuntu')
    write(tmp_path / f"lib/modules/{KERNEL}/modules.alias",
          "alias usb:v1A86p7523d*dc*dsc*dp*ic*isc*ip*in* ch341\n"
          "alias usb:v*p*d*dc*dsc*dp*ic02isc02ip01in* cdc_acm\n"
          "alias usb:v1D6Bp*d*dc*dsc*dp*ic*isc*ip*in* unrelated")
    write(tmp_path / f"lib/modules/{KERNEL}/modules.builtin", "kernel/fs/ext4.ko")
    usb = tmp_path / "sys/devices/pci0/usb1"
    write(usb / "idVendor", "1d6b")
    write(usb / "idProduct", "0002")
    write(usb / "bDeviceClass", "09")
    dev = usb / "1-2"
    for name, value in {"idVendor": "1a86", "idProduct": "7523",
                        "bDeviceClass": "ff", "dev": "189:5",
                        "product": "USB Serial", "serial": "SECRET123"}.items():
        write(dev / name, value)
    iface = dev / "1-2:1.0"
    for name, value in {"bInterfaceNumber": "00", "bInterfaceClass": "ff",
                        "bInterfaceSubClass": "01", "bInterfaceProtocol": "02",
                        "modalias": CH340}.items():
        write(iface / name, value)
    for name, target in {"usb1": usb, "1-2": dev, "1-2:1.0": iface}.items():
        link(tmp_path / "sys/bus/usb/devices" / name, target)
    return tmp_path


def bind(root, driver):
    link(root / "sys/devices/pci0/usb1/1-2/1-2:1.0/driver",
         f"../../../bus/usb/drivers/{driver}")


def add_port(root):
    bind(root, "ch341")
    port = root / "sys/devices/pci0/usb1/1-2/1-2:1.0/ttyUSB0"
    port.mkdir()
    link(root / "sys/class/tty/ttyUSB0/device", port)
    write(root / "dev/ttyUSB0")
    (root / "dev/ttyUSB0").chmod(0o660)


def codes(root):
    return [f.code for f in diagnose(collect(root)) if f.code != "ROOT"]


def test_hubs_are_skipped(root):
    assert usb_ids(root) == {"1-2": "1a86:7523"}


def test_driver_available_but_not_loaded(root):
    snap = collect(root)
    assert snap.devices[0].interfaces[0].modules == ["ch341"]
    assert codes(root) == ["NOT_LOADED"]


def test_kernel_updated_without_restart(root):
    (root / f"lib/modules/{KERNEL}").rename(root / "lib/modules/6.9.0-new")
    assert codes(root) == ["REBOOT"]


def test_kernel_without_the_driver(root):
    write(root / f"lib/modules/{KERNEL}/modules.alias")
    assert codes(root) == ["NO_DRIVER"]


def test_kernel_without_the_driver_on_a_distro_based_on_ubuntu(root):
    write(root / "etc/os-release", 'ID=linuxmint\nID_LIKE="ubuntu debian"')
    write(root / f"lib/modules/{KERNEL}/modules.alias")
    (finding,) = [f for f in diagnose(collect(root)) if f.code != "ROOT"]
    assert finding.code == "NO_DRIVER"
    assert "linux-modules-extra" in finding.fix[0]


def test_blacklist(root):
    write(root / "etc/modprobe.d/x.conf", "blacklist ch341")
    assert codes(root) == ["BLACKLISTED"]


def test_working_port(root):
    add_port(root)
    port = collect(root).devices[0].ports[0]
    assert (port.name, port.node_exists, port.group_rw) == ("ttyUSB0", True, True)
    assert codes(root) == []


def test_busy_port(root):
    add_port(root)
    write(root / "proc/4242/comm", "picocom")
    link(root / "proc/4242/fd/3", "/dev/ttyUSB0")
    holder = collect(root).devices[0].ports[0].holders[0]
    assert (holder.pid, holder.name) == (4242, "picocom")
    assert codes(root) == ["BUSY"]


BRLTTY_RULE = ('# Device: 1A86:7523\nENV{PRODUCT}=="1a86/7523/*", '
               'ENV{BRLTTY_BRAILLE_DRIVER}="bm", GOTO="brltty_usb_run"')


def test_brltty(root):
    bind(root, "usbfs")
    write(root / "proc/77/comm", "brltty")
    write(root / "usr/lib/udev/rules.d/85-brltty.rules", BRLTTY_RULE)
    (finding,) = [f for f in diagnose(collect(root)) if f.code != "ROOT"]
    assert finding.code == "BRLTTY"
    assert finding.fix[0] == (
        "sudo ln -s /dev/null /etc/udev/rules.d/85-brltty.rules")


def test_the_brltty_fix_really_disables_the_rule(root):
    write(root / "usr/lib/udev/rules.d/85-brltty.rules", BRLTTY_RULE)
    assert collect(root).devices[0].brltty_rules
    link(root / "etc/udev/rules.d/85-brltty.rules", os.devnull)
    assert collect(root).devices[0].brltty_rules == []


def test_narrow_or_commented_brltty_rules_do_not_match(root):
    write(root / "usr/lib/udev/rules.d/85-brltty.rules",
          '#ENV{PRODUCT}=="1a86/7523/*", GOTO="x"\n'
          'ENV{PRODUCT}=="1a86/7523/*", ATTR{manufacturer}=="Baum", GOTO="x"')
    assert collect(root).devices[0].brltty_rules == []


def test_modemmanager_flag_is_read_from_udev(root):
    assert not collect(root).devices[0].mm_ignored
    write(root / "run/udev/data/c189:5", "E:ID_MM_DEVICE_IGNORE=1")
    assert collect(root).devices[0].mm_ignored


def test_snapshot_does_not_contain_the_serial_number(root):
    assert "SECRET123" not in str(collect(root).to_dict())


def test_empty_system(tmp_path):
    assert codes(tmp_path) == ["NOTHING"]
