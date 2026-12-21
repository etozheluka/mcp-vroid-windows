# Contributing

Issues and pull requests are welcome.

## Where a change belongs

This is the Windows port of [nhodges/mcp-vroid](https://github.com/nhodges/mcp-vroid).

* **Windows-specific** (window handling, screen capture, `SendInput`, the
  Save As dialog, paths): here.
* **Would also help the Linux version** (tool names and arguments, OCR
  locating, VRoid flows, the UI map): upstream first. Mention the upstream
  issue or PR here if you want it ported.

## Reporting a bug

Use the bug report template. The `vroid_status` output and a capture from the
failing step help most. Check a capture before attaching it: screenshots can
show anything on that monitor.

Security problems: see [SECURITY.md](SECURITY.md), not a public issue.

## Setting up

Follow steps 1–4 of the [README](README.md#setup-step-by-step), then:

```powershell
uv sync
uv run pytest -q                       # offline, needs no VRoid
uv run python scripts/smoke_test.py    # starts the server, lists tools, calls vroid_status
```

CI runs the tests on Windows with Python 3.11 and 3.13 on every pull request.

## Pull requests

* Keep one change per pull request, and keep it small.
* Add or update a test in `tests/test_offline.py` when the change can be
  tested without VRoid.
* For changes to clicking, typing or locating, say which VRoid version,
  Windows version, resolution and display scale you tried it on.
* Don't weaken the safety guards (foreground check, no overwrite, op cap,
  VRM header check) without saying why in the pull request.
* Add a line to [CHANGELOG.md](CHANGELOG.md) under *Unreleased* for anything a
  user would notice.

By contributing you agree that your work is released under the project's
[MIT licence](LICENSE).
