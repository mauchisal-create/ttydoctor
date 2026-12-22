# ttydoctor

**Your ESP32, Arduino or USB-RS485 adapter does not show up on Linux? Run one command and find out why.**

[![tests](https://github.com/mauchisal-create/ttydoctor/actions/workflows/tests.yml/badge.svg)](https://github.com/mauchisal-create/ttydoctor/actions/workflows/tests.yml)

[Español](README.es.md)

![ttydoctor explains that brltty took a CH340 board, and shows the commands to fix it](docs/demo.svg)

`Permission denied: '/dev/ttyUSB0'`. A port that vanishes a second after you plug the board in. An empty port list in the IDE. Each has a different cause, and the answers are spread over years of forum threads. ttydoctor checks them on your machine and gives you the exact commands.

- **Read-only.** It prints the fix and you decide whether to run it.
- **It never opens the port**, so it does not reset your board or disturb a running program.
- **No dependencies.** Python 3.9 or newer, nothing else.

## Install

```bash
pipx install git+https://github.com/mauchisal-create/ttydoctor
```

Or try it without installing:

```bash
git clone https://github.com/mauchisal-create/ttydoctor
cd ttydoctor
PYTHONPATH=src python3 -m ttydoctor
```

## Use

```bash
ttydoctor          # check everything connected now
ttydoctor watch    # diagnose boards as you plug them in
sudo ttydoctor     # also see programs run by other users
ttydoctor --json   # for scripts; exits with 1 if it finds a problem
```

No board at hand? Replay a saved case from a clone of the repository:

```bash
ttydoctor --from cases/two-boards.json
```

## What it finds

| Symptom | Cause it can detect |
|---|---|
| The port vanishes right after plugging in | `brltty` (braille display support) took the USB chip |
| `Permission denied` | You are not in the port's group (`dialout`, `uucp`...) |
| Still `Permission denied` after `usermod` | You have not logged out yet |
| `Device or resource busy`, garbled data | Another program has the port open, and which one |
| Nothing works after a system update | The kernel was replaced and you need to restart |
| `lsusb` shows it, but there is no port | Driver missing, blocked or not loaded |
| `lsusb` does not show it | Charge-only cable, bad USB port or hub |
| It connects and disconnects in a loop | Cable, power or crashing firmware (`watch`) |
| Uploads fail at random | ModemManager may be probing the board |
| Not visible in Docker or WSL | The USB device was not shared |

It recognizes CH340, CP210x, FTDI, PL2303, ESP32-S3/C3 native USB, Arduino and Raspberry Pi Pico by name. Other USB serial devices work too.

## Status

This is version 0.1. A working ESP32 with native USB and a busy port were checked on a real Linux Mint 22.3 computer. The other failure cases are only tested against simulated systems (a fake `/sys`, `/proc` and `/dev`), so they **still need testing on real boards and distributions**. If it gets your case wrong, please [open an issue](https://github.com/mauchisal-create/ttydoctor/issues) with the output of `ttydoctor --snapshot`. That output has no user names, host names or serial numbers.

It only covers USB serial ports, not built-in ones such as `/dev/ttyS0` or the Raspberry Pi GPIO UART.

## How it works

```
/sys /proc /dev /etc  ->  collect.py  ->  Snapshot (JSON)  ->  checks.py  ->  render.py
```

Reading the system and diagnosing it are separate steps. Every check is a pure function over a snapshot, so a bug on someone else's laptop becomes a JSON file and a test, with no hardware needed.

## Contributing

Adding a board is one line in [`usbids.py`](src/ttydoctor/usbids.py). See [CONTRIBUTING.md](CONTRIBUTING.md).

## References

- [Ubuntu bug 1958224](https://bugs.launchpad.net/ubuntu/+source/brltty/+bug/1958224) and [bug 1990189](https://bugs.launchpad.net/ubuntu/+source/brltty/+bug/1990189): brltty and USB serial chips
- [esptool troubleshooting](https://docs.espressif.com/projects/esptool/en/latest/troubleshooting.html)
- [ModemManager port filter](https://freedesktop.org/software/ModemManager/api/latest/ref-overview-modem-filter.html)

## License

[MIT](LICENSE)
