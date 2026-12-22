"""Known USB serial hardware.

To add a board: run `lsusb`, copy the ID and add a line here.
"""

# (vid, pid): (description, kernel module)
SERIAL_CHIPS = {
    ("1a86", "7523"): ("CH340 serial adapter (ESP32/Arduino clones)", "ch341"),
    ("1a86", "7522"): ("CH340K serial adapter", "ch341"),
    ("1a86", "5523"): ("CH341 serial adapter", "ch341"),
    ("10c4", "ea60"): ("CP210x serial adapter (ESP32 boards)", "cp210x"),
    ("10c4", "ea70"): ("CP2105 dual serial adapter", "cp210x"),
    ("0403", "6001"): ("FTDI FT232R serial adapter", "ftdi_sio"),
    ("0403", "6010"): ("FTDI FT2232 dual serial adapter", "ftdi_sio"),
    ("0403", "6011"): ("FTDI FT4232 quad serial adapter", "ftdi_sio"),
    ("0403", "6014"): ("FTDI FT232H serial adapter", "ftdi_sio"),
    ("0403", "6015"): ("FTDI FT-X serial adapter", "ftdi_sio"),
    ("067b", "2303"): ("Prolific PL2303 serial adapter", "pl2303"),
    ("303a", "1001"): ("Espressif USB Serial/JTAG (ESP32-S3/C3/C6...)", "cdc_acm"),
    ("2341", "0043"): ("Arduino Uno R3", "cdc_acm"),
    ("2341", "0042"): ("Arduino Mega 2560 R3", "cdc_acm"),
    ("2e8a", "0005"): ("Raspberry Pi Pico (MicroPython)", "cdc_acm"),
    ("2e8a", "0009"): ("Raspberry Pi Pico (SDK serial)", "cdc_acm"),
    ("2e8a", "000a"): ("Raspberry Pi Pico (SDK serial)", "cdc_acm"),
    ("2e8a", "000c"): ("Raspberry Pi Debug Probe", "cdc_acm"),
}

# Boards waiting for firmware. They have no serial port, and that is normal.
BOOTLOADERS = {
    ("2e8a", "0003"): "Raspberry Pi RP2040 in BOOTSEL mode",
    ("2e8a", "000f"): "Raspberry Pi RP2350 in BOOTSEL mode",
    ("0483", "df11"): "STM32 in DFU mode",
}

SERIAL_MODULES = {
    "ch341", "cp210x", "ftdi_sio", "pl2303", "cdc_acm", "ark3116",
    "mct_u232", "usb_serial_simple", "ti_usb_3410_5052", "mos7720",
    "mos7840", "f81232", "io_ti", "keyspan", "option", "qcserial",
}
