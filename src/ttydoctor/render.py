"""Turn a diagnosis into text for the terminal."""

import textwrap
from typing import List

from .checks import describe, serial_devices
from .model import Finding, Snapshot

COLORS = {"error": "31", "warning": "33", "note": "36", "ok": "32",
          "bold": "1", "dim": "2", "cmd": "1;36"}
ICONS = {"error": "✗", "warning": "!", "note": "i", "ok": "✓"}


def clean(text: str) -> str:
    """Drop control characters: USB names come from the device itself."""
    return "".join(c for c in text if c.isprintable())


class Renderer:
    def __init__(self, color: bool = True, width: int = 80):
        self.color = color
        self.width = max(40, min(width, 88))

    def paint(self, text: str, style: str) -> str:
        return f"\033[{COLORS[style]}m{text}\033[0m" if self.color else text

    def _wrap(self, text: str, indent: str = "    ") -> List[str]:
        return textwrap.wrap(text, self.width, initial_indent=indent,
                             subsequent_indent=indent)

    def finding(self, f: Finding) -> List[str]:
        head = self.paint(f"{ICONS[f.severity]} {clean(f.title)}", f.severity)
        subject = self.paint(f"  {f.subject}", "dim") if f.subject else ""
        lines = ["  " + head + subject]
        lines += self._wrap(clean(f.why))
        if f.caution:
            lines += [self.paint(line, "warning")
                      for line in self._wrap("CAUTION: " + f.caution)]
        if f.fix:
            lines.append("")
            # Commands are never wrapped, so they can be copied.
            lines += ["      " + self.paint("$ " + c, "cmd") for c in f.fix]
            if f.then:
                lines.append("")
        if f.then:
            lines += self._wrap(f.then)
        return lines + [""]

    def report(self, snap: Snapshot, findings: List[Finding]) -> str:
        lines = [""]
        broken = {f.subject for f in findings if f.severity == "error"}
        warned = {f.subject for f in findings if f.severity == "warning"}
        for dev in serial_devices(snap):
            names = [f"/dev/{p.name}" for p in dev.ports] or [f"USB {dev.id}"]
            for name in names:
                state = ("error" if name in broken else
                         "warning" if name in warned else "ok")
                lines.append(f"  {self.paint(ICONS[state], state)} "
                             f"{self.paint(name.ljust(14), 'bold')} "
                             f"{clean(describe(dev))} "
                             f"{self.paint(dev.id if dev.ports else 'no port', 'dim')}")
        if len(lines) > 1:
            lines.append("")
        for finding in findings:
            lines += self.finding(finding)
        errors = sum(f.severity == "error" for f in findings)
        if errors:
            lines.append("  " + self.paint(
                f"{errors} problem{'s' if errors > 1 else ''} found.", "bold"))
        elif warned:
            lines.append("  " + self.paint(
                "Check the warning above before using the port.", "warning"))
        else:
            lines.append("  " + self.paint("No blocking problems found.", "ok"))
            if not snap.is_root:
                lines += self._wrap("Still busy? 'sudo ttydoctor' also shows "
                                    "programs run by other users.", "  ")
        return "\n".join(lines) + "\n"
