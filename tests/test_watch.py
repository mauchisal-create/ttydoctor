"""Drive the watch loop with a scripted USB bus and clock."""

import pytest

from ttydoctor import cli
from ttydoctor.model import Snapshot
from ttydoctor.render import Renderer


def run(monkeypatch, states):
    clock = [0.0]
    feed = iter(states)

    def sleep(_):
        clock[0] += 1

    def ids():
        try:
            return next(feed)
        except StopIteration:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", sleep)
    monkeypatch.setattr(cli.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(cli, "usb_ids", ids)
    monkeypatch.setattr(cli, "collect", lambda: Snapshot())
    out = []
    with pytest.raises(KeyboardInterrupt):
        cli.watch(Renderer(color=False), out.append)
    return "\n".join(out)


BOARD = {"1-2": "1a86:7523"}


def test_reports_after_the_board_settles(monkeypatch):
    text = run(monkeypatch, [{}, BOARD, BOARD, BOARD, BOARD])
    assert text.count("+ connected") == 1
    assert text.count("problem found") == 1


def test_warns_about_a_device_that_keeps_dropping(monkeypatch):
    text = run(monkeypatch, [{}] + [BOARD, {}] * 3)
    assert "keeps disconnecting" in text


def test_silent_while_nothing_changes(monkeypatch):
    assert "connected" not in run(monkeypatch, [BOARD] * 5)
