"""Command line interface."""

import argparse
import json
import os
import shutil
import sys
import time
from dataclasses import asdict
from typing import Callable, Dict, List, Optional

from . import __version__
from .checks import describe, diagnose
from .collect import collect, usb_ids
from .model import Device, Snapshot
from .render import Renderer

POLL_SECONDS = 0.3
SETTLE_SECONDS = 2.0  # brltty needs a moment to take the port away
FLAP_COUNT, FLAP_WINDOW = 3, 15.0


class FlapDetector:
    """Notices a device that keeps disconnecting."""

    def __init__(self):
        self.drops: Dict[str, List[float]] = {}

    def dropped(self, busid: str, now: float) -> bool:
        recent = [t for t in self.drops.get(busid, []) if now - t < FLAP_WINDOW]
        recent.append(now)
        self.drops[busid] = recent
        return len(recent) >= FLAP_COUNT


def watch(renderer: Renderer, out: Callable[[str], None]) -> None:
    out("  Watching USB. Plug in or unplug your board (Ctrl+C to stop).")
    known = usb_ids()
    flaps = FlapDetector()
    settle_at: Optional[float] = None
    while True:
        time.sleep(POLL_SECONDS)
        now = time.monotonic()
        current = usb_ids()
        for busid in sorted(current.keys() - known.keys()):
            vid, pid = current[busid].split(":")
            name = describe(Device(busid, vid, pid))
            if name == "USB serial device":
                name = "USB device"
            out(f"  {renderer.paint('+ connected', 'ok')}     {name} {vid}:{pid}")
            settle_at = now + SETTLE_SECONDS
        for busid in sorted(known.keys() - current.keys()):
            out(f"  {renderer.paint('- disconnected', 'warning')}  {known[busid]}")
            if flaps.dropped(busid, now):
                out(renderer.paint(
                    "  ! It keeps disconnecting. Suspect the cable, the hub, not "
                    "enough power, or a program that restarts in a loop.", "error"))
        known = current
        if settle_at and now >= settle_at:
            settle_at = None
            snap = collect()
            out(renderer.report(snap, diagnose(snap)))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ttydoctor",
        description="Find out why your USB serial port is not working on Linux.",
        epilog="It only reads: it never changes your system or opens the port. "
               "Exit status: 0 no blocking problems, 1 problems found, 2 error.")
    parser.add_argument("command", nargs="?", choices=["watch"],
                        help="watch: diagnose boards as you plug them in")
    parser.add_argument("--json", action="store_true",
                        help="print the diagnosis as JSON")
    parser.add_argument("--snapshot", action="store_true",
                        help="print the raw state to attach to a bug report")
    parser.add_argument("--from", dest="source", metavar="FILE",
                        help="diagnose a saved snapshot instead of this computer")
    parser.add_argument("--no-color", action="store_true", help="plain text")
    parser.add_argument("--version", action="version",
                        version=f"ttydoctor {__version__}")
    return parser


def _load(path: str) -> Snapshot:
    with open(path, encoding="utf-8") as handle:
        return Snapshot.from_dict(json.load(handle))


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command and (args.json or args.snapshot or args.source):
        parser.error("watch cannot be combined with --json, --snapshot or --from")
    if not sys.platform.startswith("linux") and not args.source:
        print("ttydoctor only works on Linux.", file=sys.stderr)
        return 2

    color = (sys.stdout.isatty() and not args.no_color
             and "NO_COLOR" not in os.environ)
    renderer = Renderer(color, shutil.get_terminal_size().columns - 2)

    if args.command == "watch":
        try:
            watch(renderer, lambda text: print(text, flush=True))
        except KeyboardInterrupt:
            print()
        return 0

    try:
        snap = _load(args.source) if args.source else collect()
    except (OSError, ValueError, TypeError, AttributeError) as error:
        print(f"ttydoctor: cannot read {args.source}: {error}", file=sys.stderr)
        return 2
    if args.snapshot:
        print(json.dumps(snap.to_dict(), indent=2))
        return 0
    findings = diagnose(snap)
    if args.json:
        print(json.dumps({"version": __version__,
                          "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        print(renderer.report(snap, findings))
    return 1 if any(f.severity == "error" for f in findings) else 0
