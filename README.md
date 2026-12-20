# mcp-vroid-windows

**Drive VRoid Studio from any MCP client, on Windows 10/11.** Launch the app,
look at it, find widgets in the picture, click and type, set parameters, and
export a `.vrm` — all as MCP tools.

This is a Windows port of **[nhodges/mcp-vroid](https://github.com/nhodges/mcp-vroid)**
by Nuri Hodges (MIT), which does the same on Linux/Hyprland. The tool names,
arguments, OCR locating and VRoid flows are upstream's; only the platform
layer (window, capture, input, save dialog) was rewritten for Win32, and a
few safety guards were added. Some guard ideas come from reading
[shi3z/mac-vroid-harness](https://github.com/shi3z/mac-vroid-harness)
(no code copied).

## Why

VRoid Studio has no scripting API, no CLI, no plugin surface. The only way in
is the one a person uses: look at the window and move the mouse. So this
screenshots the window, locates things with OCR and colour matching, and
injects real pointer and keyboard events. The MCP client's model is the eyes;
these tools are the hands.

```
   ImageGrab ──► PNG ──► tesseract / cv2 ──► (x, y) ──► SendInput
       ▲                                                   │
       └──────────────────  screenshot again  ◄────────────┘
```

## Demo (upstream, Linux)

![The VRoid editor's Body tab, driven: parameters panel with typed values](docs/editor-parameters.png)

![The VRoid hair editor with a procedural hair group selected and its parameters open](docs/hair-editor.png)

![The Export as VRM screen with the VRM Settings modal, required fields being typed](docs/export-vrm.png)

## Install

You need three things:

1. **VRoid Studio** from Steam (app id `1486350`), English UI.
2. **Tesseract OCR for Windows** — the UB-Mannheim build
   (<https://github.com/UB-Mannheim/tesseract/wiki>). Its default install path,
   `C:\Program Files\Tesseract-OCR\tesseract.exe`, is what this server looks
   for; elsewhere, set `MCP_VROID_TESSERACT`. English data is included.
3. **Python 3.11+** and **[uv](https://docs.astral.sh/uv/)**.

```powershell
cd D:\mcp-vroid-windows
uv sync
uv run pytest -q          # offline tests, no VRoid needed
```

Register it with Claude Code:

```powershell
claude mcp add vroid -- uv run --directory D:\mcp-vroid-windows mcp-vroid
```

…or with any client that takes an `mcpServers` block:

```json
{
  "mcpServers": {
    "vroid": {
      "command": "uv",
      "args": ["run", "--directory", "D:\\mcp-vroid-windows", "mcp-vroid"]
    }
  }
}
```

Then call `vroid_status`, and if it looks healthy, `vroid_launch()`.

Optional environment variables:

| var | default | meaning |
|---|---|---|
| `MCP_VROID_TESSERACT` | `C:\Program Files\Tesseract-OCR\tesseract.exe`, then `PATH` | tesseract.exe |
| `MCP_VROID_CAPTURES` | `Documents\mcp-vroid\captures` | where screenshots are written |
| `MCP_VROID_OUT` | `Documents\mcp-vroid\out` | default dir for exports/saves |
| `MCP_VROID_PLACE` | `max` | `max` maximises VRoid; `left` / `right` puts it on one side so the rest of the screen (your MCP client) stays visible |
| `MCP_VROID_SPLIT` | `0.6` | share of the screen VRoid gets with `left` / `right` |
| `MCP_VROID_MAX_OPS` | `3000` | input operations allowed per `vroid_launch` |
| `MCP_VROID_MAX_IMAGE_PX` | `1600` | longest edge of images sent to the client (0 = never downscale) |

## Tools

The same 18 tools as upstream.

| tool | what it does |
|---|---|
| `vroid_launch(restart=false, timeout=240)` | Start VRoid via `steam://rungameid/1486350` if needed, move it on-screen if it opened off every monitor, focus + maximise it (or put it on one side, `MCP_VROID_PLACE`), remember the window that was in front, reset the op cap. `restart=true` kills VRoid first — unsaved work is lost. |
| `vroid_status()` | Window present/focused/title/exe/geometry, the foreground window, open VRoid dialogs, ops used, whether tesseract is found. Read-only. |
| `vroid_release()` | Bring back the window that was in front before. VRoid keeps running. |
| `vroid_screenshot(region?, tag?, whole_screen?, full_resolution?)` | Capture the window (or VRoid's whole monitor, for the Save As dialog). |
| `vroid_find_text(query, region?, exact?, limit?)` | Fresh capture + tesseract; matching word boxes in image px. |
| `vroid_find_button(color='primary'\|'disabled', label?, region?)` | VRoid's `#0096FA` pills, found by colour. A grey pill means *disabled*. |
| `vroid_current_screen()` | `start` / `editor` / `export_vrm` / `hair_editor` / `unknown`. |
| `vroid_click(x, y, space='image', button='left', double=false)` | Glide, press, hold 100 ms, release. |
| `vroid_drag(x1, y1, x2, y2, space='image', button='left')` | Press → 24-step glide → release. Right-drag orbits, middle-drag pans. |
| `vroid_scroll(dy, dx=0, x?, y?, space='image')` | Wheel; positive `dy` scrolls down. |
| `vroid_type(text, clear_first=false)` | Unicode keystrokes into the focused widget. |
| `vroid_key(combo, times=1)` | `Return`, `Escape`, `ctrl+s`, `ctrl+shift+s`, … |
| `vroid_new_character(base='Fem'\|'Masc')` | Start screen → Create New → base → editor. |
| `vroid_open_tab(name)` | Face / Hairstyle / Body / Outfit / Accessories / Look. |
| `vroid_set_slider(label, value)` | Scroll the Parameters panel to the row, type an exact value. |
| `vroid_set_color(label, hex)` | Same, for a `#RRGGBB` box. |
| `vroid_export_vrm(path, avatar_name, creator, version='1.0')` | The whole Export-as-VRM walk, through the Windows Save As dialog, then a VRM header check. |
| `vroid_save_project(name?)` | Save As to a new `.vroid` path, or a plain Save with no argument. |

## What changed from upstream

| upstream (Linux) | this port (Windows) |
|---|---|
| `hyprctl` window lookup, workspace 9, fullscreen | Win32 `EnumWindows`: a `UnityWndClass` window of `VRoidStudio.exe` (or titled `VRoid Studio…`); maximise; moved onto the primary monitor if off-screen |
| `grim` + layout/scale maths | `PIL.ImageGrab` of the client area; process is per-monitor DPI aware, so image px = screen px everywhere |
| C virtual-pointer helper + X11 XTEST | `SendInput` via ctypes: absolute mouse over the virtual desktop, wheel, virtual keys, Unicode text |
| Wine save dialog, `Z:\` path, OCR for the Save button | native Save As dialog: the file name is set with `WM_SETTEXT`, read back, and Save pressed with `BM_CLICK` (typing fallback) |
| `session_env.py`, `native/`, `python-xlib` | removed |
| `vroid_release` returns to the previous workspace | refocuses the previously active window |

Guards added:

* **Foreground check before every input**: the foreground window must belong
  to the VRoid process (its main window or its own Save As dialog).
* **Never overwrites**: `vroid_export_vrm` and `vroid_save_project(name)`
  refuse if the target exists (upstream deleted it first). A plain Save
  still updates the project's own file — that is VRoid's own save.
* **Operation cap**: at most `MCP_VROID_MAX_OPS` inputs per `vroid_launch`.
* **Export check**: the written file must be glTF 2.0 binary (`glTF` magic,
  version 2, declared length = file size) with a `VRMC_vrm` / `VRM` extension.
* **Unity quirks**: clicks are held 100 ms (Unity drops clicks under ~90 ms);
  `clear_first` uses End + Backspace because Ctrl+A does not select in Unity
  text fields.

## How it works

The loop is **see → locate → act → see again**:

1. `vroid_launch()`
2. `vroid_screenshot()` — the image goes to the client's model, which *looks* at it
3. `vroid_find_text("Export")` or `vroid_find_button()` for coordinates
4. `vroid_click(x, y)` — always with coordinates from a *fresh* capture
5. `vroid_screenshot()` to confirm what actually happened

Tools take and return **image px** (`space="image"`): pixels of a capture of
VRoid's client area. `space="window"` is the same px relative to the client
area, `space="layout"` is absolute screen px. If the picture you were shown
was downscaled for transport, multiply what you read off it by the inverse
of the reported `downscale` — or ask `vroid_find_text`, which reports
native px.

Rules of thumb from upstream:

* **Read the whole frame, not a crop** — modals sit mid-screen and swallow clicks.
* **Don't judge change by the 3D viewport**, which dithers every frame.
* **Prefer numeric boxes to slider drags.**
* **Primary buttons are found by colour, not text.**

The UI map in **[docs/ui-map.md](docs/ui-map.md)** is upstream's, measured on
VRoid 2.14.0 at 2560×1440 fullscreen.

## Limitations

* **Split screen.** VRoid's side panels keep a fixed pixel width, so anchors are measured from the edge each widget hugs; the window must still be wide enough for both panels and a viewport (about 1300 px).
* **Calibration.** The fractional anchors (toolbar icons, rails, value boxes)
  and a few fixed pixel crops were measured upstream on a fullscreen Linux
  capture. Here the capture is the maximised window's client area, so expect
  to re-measure some of them on your monitor and VRoid version.
* **OCR is imperfect**; white-on-blue labels are lost (hence
  `vroid_find_button`), hex codes can be misread — check typed values in a
  screenshot.
* **It drives your real mouse and keyboard.** While it runs, don't touch
  them; anything that steals focus makes the next input refuse.
* **Elevation.** If VRoid runs as administrator and this server does not,
  Windows blocks the input (UIPI) and `SendInput` raises.
* **Single instance, attended use.** One VRoid window, one desktop, no headless mode.

## Security

This server injects real input into your desktop session and takes
screenshots of it. Screenshots may capture anything on that monitor and are
written to disk unencrypted. Input only goes to VRoid's process, but a
careless prompt can still click anywhere inside VRoid.
`vroid_launch(restart=true)` loses unsaved work. Run it attended, and treat
the captures directory as sensitive.

## Development

```powershell
uv run pytest -q                                 # offline tests
uv run python scripts/smoke_test.py              # start the server, list tools, call vroid_status
uv run python scripts/smoke_test.py --screenshot # + one passive capture if VRoid is open
uv run vroid-driver shot                         # the driver CLI
```

```
src/mcp_vroid/server.py       MCP tool definitions (stdio)
src/mcp_vroid/driver/
  window.py                   Win32: find / launch / focus / maximise / dialogs
  capture.py                  ImageGrab + the Shot coordinate helper
  locate.py                   tesseract OCR + colour button matching (upstream)
  input.py                    SendInput mouse/keyboard, focus guard, op cap
  actions.py                  the VRoid flows (upstream) + Save As dialog
  paths.py                    dirs, tesseract path, overwrite + VRM header guards
tests/test_offline.py         tests that need no VRoid
```

## Licence

MIT — see [LICENSE](LICENSE). Original work © Nuri Hodges; Windows port
changes under the same licence. VRoid Studio is a product of pixiv Inc.; this
project is unaffiliated with pixiv and simply drives the app's UI.
