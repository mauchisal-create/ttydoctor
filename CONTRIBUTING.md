# Contributing

Setup: `python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'`. Tests: `.venv/bin/pytest`.

**Add a board.** Run `lsusb`, copy the ID and add a line to `src/ttydoctor/usbids.py`.

**Report a wrong diagnosis.** Open an issue with the output of `ttydoctor --snapshot`.

**Add a check.**

1. Save a snapshot of the problem as `cases/my-problem.json`.
2. Write the codes you expect in `cases/expected/my-problem.json`, such as `["MY_CODE"]`.
3. Add a function to `src/ttydoctor/checks.py` and list it in `DEVICE_CHECKS` or `PORT_CHECKS`.

Rules for checks: never write to the system, never open the port, and only report a cause when there is evidence for it. A wrong answer is worse than no answer.
