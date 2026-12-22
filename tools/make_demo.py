"""Draw docs/demo.svg from the real output for cases/brltty.json."""

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ttydoctor.checks import diagnose  # noqa: E402
from ttydoctor.model import Snapshot  # noqa: E402
from ttydoctor.render import Renderer  # noqa: E402

STYLES = {"31": "#ff7b72", "33": "#e3b341", "36": "#79c0ff", "32": "#7ee787",
          "1": "#ffffff", "2": "#8b949e", "1;36": "#79c0ff"}
CHAR, LINE, PAD = 8.4, 20, 24


def spans(line):
    column = 0
    for style, styled, plain in re.findall(
            r"\033\[([\d;]+)m(.*?)\033\[0m|([^\033]+)", line):
        text = styled or plain
        if text.strip():
            color = STYLES.get(style, "#c9d1d9")
            weight = ' font-weight="bold"' if style.startswith("1") else ""
            yield (f'<tspan x="{PAD + column * CHAR:.1f}" fill="{color}"{weight} '
                   f'textLength="{len(text) * CHAR:.1f}">{html.escape(text)}</tspan>')
        column += len(text)


snap = Snapshot.from_dict(json.loads((ROOT / "cases/brltty.json").read_text()))
output = Renderer(True, 78).report(snap, diagnose(snap)).rstrip()
lines = ["\033[32m$\033[0m ttydoctor"] + output.split("\n")
width, height = int(80 * CHAR + 2 * PAD), len(lines) * LINE + 70
rows = "\n".join(
    f'<text y="{62 + n * LINE}" xml:space="preserve">{"".join(spans(line))}</text>'
    for n, line in enumerate(lines))
dots = "".join(f'<circle cx="{26 + 20 * n}" cy="22" r="6" fill="{c}"/>'
               for n, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")))
(ROOT / "docs/demo.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
    f'width="{width}" height="{height}" role="img" '
    'aria-label="ttydoctor explains that brltty took a CH340 board" '
    'font-family="ui-monospace, Menlo, Consolas, monospace" font-size="14">'
    f'<rect width="100%" height="100%" rx="10" fill="#0d1117"/>{dots}\n{rows}\n</svg>\n')
