# Changelog

All notable changes to this project are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions
follow [semantic versioning](https://semver.org/).

## [Unreleased] — Windows port

### Changed

* Platform layer rewritten for Windows 10/11: Win32 window lookup, focus,
  maximise and off-screen recovery; `PIL.ImageGrab` capture with per-monitor
  DPI awareness; `SendInput` mouse, wheel, keys and Unicode text; launch via
  `steam://rungameid/1486350`; the native Save As dialog is filled with
  `WM_SETTEXT` and confirmed with `BM_CLICK`.
* `vroid_release` refocuses the previously active window instead of a
  Hyprland workspace.
* Tesseract path is configurable (`MCP_VROID_TESSERACT`).

### Added

* Guards: no tool overwrites an existing file; input cap per launch
  (`MCP_VROID_MAX_OPS`); exported files must be glTF 2.0 with a VRM
  extension; clicks held 100 ms for Unity.
* Offline tests (`tests/test_offline.py`).
* README: step-by-step Windows setup, Claude Code / Claude Desktop config,
  licensing (code, third-party, VRM avatar licence fields), tips and
  troubleshooting; credits to the Linux original up top.

### Removed

* `session_env.py`, `native/` (Wayland pointer helper), `python-xlib`.

## [0.1.0] — 2026-08-24

First public release.

### Added

* **MCP server** (`mcp-vroid`, stdio) exposing 18 tools over VRoid Studio:
  * lifecycle — `vroid_launch`, `vroid_status`, `vroid_release`
  * seeing — `vroid_screenshot`, `vroid_find_text`, `vroid_find_button`,
    `vroid_current_screen`
  * raw input — `vroid_click`, `vroid_drag`, `vroid_scroll`, `vroid_type`,
    `vroid_key`
  * flows — `vroid_new_character`, `vroid_open_tab`, `vroid_set_slider`,
    `vroid_set_color`, `vroid_export_vrm`, `vroid_save_project`
* **Driver engine** (`mcp_vroid.driver`): `grim` capture, tesseract OCR and
  OpenCV colour matching for locating, `hyprctl` for window management, and
  input through a `zwlr_virtual_pointer_unstable_v1` helper (pointer) plus
  X11 XTEST (keyboard and wheel).
* **`native/vpointer`** — a small C client for the Wayland virtual-pointer
  protocol, built by `native/build.sh`. Moves the real compositor cursor and
  needs no `/dev/uinput` access.
* **Session-environment recovery** so the server works when an MCP client
  launches it with a sanitised environment.
* **Focus guard** — every acting tool refuses to run unless VRoid Studio is
  the focused window; the idle screensaver is dismissed rather than typed
  into.
* **`vroid-driver` CLI** for driving the same engine from a shell.
* `scripts/smoke_test.py` — starts the server, lists tools, calls the
  read-only ones; never sends input.
* Documentation: README, [`docs/ui-map.md`](docs/ui-map.md).

### Known limitations

Calibrated against VRoid Studio 2.14.0 (English) at 2560×1440 / scale 1.25 on
Hyprland. See the README's *Limitations and brittleness* section.

[0.1.0]: https://github.com/nhodges/mcp-vroid/releases/tag/v0.1.0
