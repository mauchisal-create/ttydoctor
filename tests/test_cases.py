"""Every file in cases/ is a saved situation plus the codes it must produce."""

import json
from pathlib import Path

import pytest

from ttydoctor.checks import diagnose
from ttydoctor.model import Snapshot
from ttydoctor.render import Renderer

CASES = sorted((Path(__file__).parent.parent / "cases").glob("*.json"))


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_case(path):
    snap = Snapshot.from_dict(json.loads(path.read_text()))
    expected = json.loads((path.parent / "expected" / path.name).read_text())
    findings = diagnose(snap)
    assert [f.code for f in findings] == expected
    text = Renderer(color=False).report(snap, findings)
    for finding in findings:
        for command in finding.fix:
            assert command in text  # commands stay whole, ready to copy


def test_every_case_has_an_expectation():
    assert CASES
    expected = {p.name for p in (CASES[0].parent / "expected").glob("*.json")}
    assert expected == {p.name for p in CASES}
