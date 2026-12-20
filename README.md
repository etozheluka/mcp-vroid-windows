# mcp-vroid-windows — VRoid Studio MCP server for Windows

**Let Claude (or any MCP client) drive VRoid Studio on Windows 10/11.**
Launch the app, look at it, find widgets on screen, click and type, set body,
face, hair and outfit parameters, and export a `.vrm` avatar, all through MCP
tools.

> **Credits.** This is the **Windows version** of
> **[nhodges/mcp-vroid](https://github.com/nhodges/mcp-vroid)** by
> **Nuri Hodges**, which does the same on **Linux (Hyprland/Wayland)**.
> The tool names, their arguments, the OCR locating and the VRoid flows are
> Nuri's work. This fork rewrote the platform layer (window, screen capture,
> mouse/keyboard input, the Save As dialog) for Win32 and added safety guards.
> Some guard ideas came from reading
> [shi3z/mac-vroid-harness](https://github.com/shi3z/mac-vroid-harness)
> (no code copied). If you're on Linux, use the original.

| | Linux | Windows |
|---|---|---|
| Repository | [nhodges/mcp-vroid](https://github.com/nhodges/mcp-vroid) | this one |
| Window / focus | `hyprctl` | Win32 `EnumWindows`, `SetForegroundWindow` |
| Screen capture | `grim` | `PIL.ImageGrab` |
| Input | virtual-pointer helper + XTEST | `SendInput` |
| Save dialog | Wine dialog | native Windows Save As |

**Keywords:** MCP server, Model Context Protocol, VRoid Studio, VRM, avatar,
Claude, Claude Code, Claude Desktop, Windows, GUI automation.

## Why

VRoid Studio has no scripting API, no CLI and no plugin interface. The only
way in is the one a person uses: look at the window and move the mouse. So
this server takes screenshots, finds things with OCR and colour matching, and
sends real mouse and keyboard events. The MCP client's model is the eyes;
these tools are the hands.

```
   ImageGrab ──► PNG ──► tesseract / cv2 ──► (x, y) ──► SendInput
       ▲                                                   │
       └──────────────────  screenshot again  ◄────────────┘
```

## What it looks like (screenshots from the Linux original)

![The VRoid editor's Body tab, driven: parameters panel with typed values](docs/editor-parameters.png)

![The VRoid hair editor with a procedural hair group selected and its parameters open](docs/hair-editor.png)

![The Export as VRM screen with the VRM Settings modal, required fields being typed](docs/export-vrm.png)

## Setup, step by step

You need **VRoid Studio**, **Tesseract OCR**, **uv** (which also provides
Python) and **git**. All are free. The `winget` commands below run in
PowerShell; installing each by hand from its website works just as well.

### 1. VRoid Studio

1. Install Steam (`winget install Valve.Steam`), sign in, and install
   **VRoid Studio** (free, Steam app id `1486350`).
2. Start it once and set the UI language to **English** (Settings →
   Language). OCR looks for English labels.
3. Close it again. The server starts it through Steam when needed.

### 2. Tesseract OCR

```powershell
winget install UB-Mannheim.TesseractOCR
```

Or use the installer from <https://github.com/UB-Mannheim/tesseract/wiki>.
The default path, `C:\Program Files\Tesseract-OCR\tesseract.exe`, is where
the server looks. If you install it somewhere else, set
`MCP_VROID_TESSERACT` to the full path of `tesseract.exe` (see
[Settings](#settings)).

### 3. uv and git

```powershell
winget install astral-sh.uv
winget install Git.Git
```

Open a **new** PowerShell window afterwards so both are on `PATH`. uv
downloads a matching Python (3.11+) by itself; you don't need to install one.

### 4. Get the code

```powershell
git clone https://github.com/etozheluka/mcp-vroid-windows.git C:\tools\mcp-vroid-windows
cd C:\tools\mcp-vroid-windows
uv sync
uv run pytest -q
```

Any folder works; the examples below use `C:\tools\mcp-vroid-windows`.
The tests run offline and need no VRoid. All of them should pass. Two are
skipped if Tesseract isn't found.

### 5. Check it before connecting a client

```powershell
uv run python scripts/smoke_test.py
```

This starts the server, lists its 18 tools and calls `vroid_status`. In the
status, `tesseract` should be `true`.

### 6. Connect your MCP client

**Claude Code:**

```powershell
claude mcp add vroid --scope user -- uv run --directory C:\tools\mcp-vroid-windows mcp-vroid
```

**Claude Desktop:** open Settings → Developer → Edit Config and add:

```json
{
  "mcpServers": {
    "vroid": {
      "command": "uv",
      "args": ["run", "--directory", "C:\\tools\\mcp-vroid-windows", "mcp-vroid"]
    }
  }
}
```

Restart Claude Desktop afterwards. If it can't find `uv`, replace `"uv"` with
the full path that `where.exe uv` prints.

**Any other MCP client:** use the same `command` / `args` over stdio.

### 7. First run

Ask your client something like:

> Call vroid_status. Then launch VRoid, make a new Fem character, open the
> Body tab and set Head Size to -0.15. Show me a screenshot.

To keep the chat visible while VRoid works, put VRoid on one side of the
screen with `MCP_VROID_PLACE=left` (see [Settings](#settings)).
**Don't touch the mouse or keyboard while a tool is running**: the server
moves your real cursor.

## Settings

All are optional environment variables. Set them in the client's MCP config
(an `"env": { ... }` block next to `"args"`) or in your user environment.

| variable | default | meaning |
|---|---|---|
| `MCP_VROID_TESSERACT` | `C:\Program Files\Tesseract-OCR\tesseract.exe`, then `PATH` | path to tesseract.exe |
| `MCP_VROID_CAPTURES` | `Documents\mcp-vroid\captures` | where screenshots are written |
| `MCP_VROID_OUT` | `Documents\mcp-vroid\out` | default folder for exports and saves |
| `MCP_VROID_PLACE` | `max` | `max` maximises VRoid; `left` / `right` keeps it on one side so your MCP client stays visible |
| `MCP_VROID_SPLIT` | `0.6` | share of the screen VRoid gets with `left` / `right` |
| `MCP_VROID_MAX_OPS` | `3000` | input operations allowed per `vroid_launch` |
| `MCP_VROID_MAX_IMAGE_PX` | `1600` | longest edge of images sent to the client (0 = never downscale) |

Outputs go to `Documents` by default on purpose. MSIX-packaged apps (the
Claude desktop app is one) redirect their child processes' writes under
`%LOCALAPPDATA%` into a private folder, so files written there can seem to
vanish.

## Tools

The same 18 tools as upstream.

| tool | what it does |
|---|---|
| `vroid_launch(restart=false, timeout=240)` | Starts VRoid via `steam://rungameid/1486350` if needed. Moves it on-screen if it opened off every monitor, focuses and maximises it (or puts it on one side, `MCP_VROID_PLACE`), remembers the window that was in front, and resets the op cap. `restart=true` kills VRoid first, and unsaved work is lost. |
| `vroid_status()` | Window present/focused/title/exe/geometry, the foreground window, open VRoid dialogs, ops used, whether tesseract is found. Read-only. |
| `vroid_release()` | Brings back the window that was in front before. VRoid keeps running. |
| `vroid_screenshot(region?, tag?, whole_screen?, full_resolution?)` | Captures the window (or VRoid's whole monitor, for the Save As dialog). |
| `vroid_find_text(query, region?, exact?, limit?)` | Fresh capture + tesseract; matching word boxes in image px. |
| `vroid_find_button(color='primary'\|'disabled', label?, region?)` | VRoid's `#0096FA` pills, found by colour. A grey pill means *disabled*. |
| `vroid_current_screen()` | `start` / `editor` / `export_vrm` / `hair_editor` / `unknown`. |
| `vroid_click(x, y, space='image', button='left', double=false)` | Glides, presses, holds 100 ms, releases. |
| `vroid_drag(x1, y1, x2, y2, space='image', button='left')` | Press → 24-step glide → release. Right-drag orbits, middle-drag pans. |
| `vroid_scroll(dy, dx=0, x?, y?, space='image')` | Mouse wheel; positive `dy` scrolls down. |
| `vroid_type(text, clear_first=false)` | Unicode keystrokes into the focused widget. |
| `vroid_key(combo, times=1)` | `Return`, `Escape`, `ctrl+s`, `ctrl+shift+s`, … |
| `vroid_new_character(base='Fem'\|'Masc')` | Start screen → Create New → base → editor. |
| `vroid_open_tab(name)` | Face / Hairstyle / Body / Outfit / Accessories / Look. |
| `vroid_set_slider(label, value)` | Scrolls the Parameters panel to the row and types an exact value. |
| `vroid_set_color(label, hex)` | Same, for a `#RRGGBB` box. |
| `vroid_export_vrm(path, avatar_name, creator, version='1.0')` | The whole Export-as-VRM walk, through the Windows Save As dialog, then a VRM header check. |
| `vroid_save_project(name?)` | Save As to a new `.vroid` path, or a plain Save with no argument. |

## How it works

The loop is **see → locate → act → see again**:

1. `vroid_launch()`
2. `vroid_screenshot()`: the image goes to the client's model, which *looks* at it
3. `vroid_find_text("Export")` or `vroid_find_button()` for coordinates
4. `vroid_click(x, y)`, always with coordinates from a *fresh* capture
5. `vroid_screenshot()` to confirm what actually happened

Tools take and return **image px** (`space="image"`): pixels of a capture of
VRoid's client area. `space="window"` is the same px relative to the client
area, and `space="layout"` is absolute screen px. If the picture you were
shown was downscaled for transport, multiply what you read off it by the
inverse of the reported `downscale`, or ask `vroid_find_text`, which reports
native px.

Rules of thumb (from upstream, still true on Windows):

* **Read the whole frame, not a crop**: modals sit mid-screen and swallow clicks.
* **Don't judge change by the 3D viewport**, which dithers every frame.
* **Prefer numeric boxes to slider drags.**
* **Primary buttons are found by colour, not text.**

The UI map in **[docs/ui-map.md](docs/ui-map.md)** is upstream's, measured on
VRoid 2.14.0 at 2560×1440 fullscreen.

## Tips from building a full avatar

These are from making a complete character (body, face, hair, outfit, cap,
outline, two VRM exports) on VRoid 2.17.1:

* **Don't press Tab between text fields.** Unity text boxes take Tab as a
  literal tab character, so it ends up in the avatar's name or author. Click
  the next field instead.
* **Not every slider runs 0–1.** Body and face sliders do; many outfit
  sliders run 0–100. Read the value box after typing.
* **Clothes are recoloured in Edit Texture → Shader Color** (Base and Shade
  colour). On closing the texture editor, pick **Save as new item**, or the
  change is lost.
* **Paint on a new layer.** Mouse strokes can go wrong; a separate layer is
  easy to undo or delete. Painting straight on the UV map with a wide brush is
  more reliable than painting on the small 3D view.
* **The material count and atlas size are set on the export screen** (Reduce
  Materials). With 2 materials, VRoid only offers a 4096 or 2048 atlas.
* **Fill in the licence fields at export.** They are stored in the `.vrm` (see
  [Licensing](#licensing)).
* **Save as new versions** (`name_1.1.vroid`, …) instead of overwriting, so
  you can always go back.

## Safety guards

* **Foreground check before every input**: the foreground window must belong
  to the VRoid process (its main window or its own Save As dialog). If you
  click another window mid-run, the next input refuses instead of clicking
  into your other app.
* **Never overwrites**: `vroid_export_vrm` and `vroid_save_project(name)`
  refuse if the target exists (upstream deleted it first). A plain Save
  still updates the project's own file; that is VRoid's own save.
* **Operation cap**: at most `MCP_VROID_MAX_OPS` inputs per `vroid_launch`.
* **Export check**: the written file must be glTF 2.0 binary (`glTF` magic,
  version 2, declared length = file size) with a `VRMC_vrm` / `VRM` extension.
* **Unity quirks handled**: clicks are held 100 ms (Unity drops clicks under
  ~90 ms); `clear_first` uses End + Backspace because Ctrl+A doesn't select
  in Unity text fields.

## Limitations

* **It drives your real mouse and keyboard.** While it runs, don't touch
  them. A mouse movement during a drag becomes part of the drag (in a paint
  tool, that's a scribble).
* **Window size.** VRoid's side panels keep a fixed pixel width, so anchors
  are measured from the edge each widget hugs. The window still needs to be
  wide enough for both panels and a viewport (about 1300 px).
* **Calibration.** Some anchors (toolbar icons, rails, value boxes) were
  measured upstream on a fullscreen 2560×1440 capture. Expect to re-measure
  a few on other monitors and VRoid versions. Tested on VRoid 2.17.1, Windows 11.
* **OCR is imperfect.** White-on-blue labels are lost (hence
  `vroid_find_button`), and hex codes can be misread, so check typed values in
  a screenshot.
* **Elevation.** If VRoid runs as administrator and this server doesn't,
  Windows blocks the input (UIPI) and `SendInput` raises.
* **Single instance, attended use.** One VRoid window, one desktop, no headless mode.

## Troubleshooting

| symptom | fix |
|---|---|
| `refusing to act: focused window is not VRoid Studio` | Another window took focus (a notification, you clicked elsewhere). Call the tool again; it refocuses VRoid first. |
| `tesseract: false` in `vroid_status` | Install Tesseract (step 2) or set `MCP_VROID_TESSERACT`. |
| VRoid never appears | Start Steam and sign in; the launch goes through `steam://rungameid/1486350`. |
| Clicks land in the wrong place | Display scaling changed while VRoid was open, or the window is too narrow. Use `MCP_VROID_PLACE=max` and take a fresh screenshot. |
| Windows' Snap Assist pops up | Use one placement mode consistently; the server leaves a window alone if it's already on the requested side. |
| Exported files "disappear" | They're under `Documents\mcp-vroid\out` unless you set `MCP_VROID_OUT`. |
| `SendInput` raises an access error | VRoid is running as administrator; start it normally. |

## Security

This server sends real input to your desktop session and takes screenshots of
it. Screenshots may capture anything on that monitor and are written to disk
unencrypted. Input only goes to VRoid's process, but a careless prompt can
still click anywhere inside VRoid. `vroid_launch(restart=true)` loses unsaved
work. Run it while you're at the computer, and treat the captures folder as
private.

## Licensing

**This code** is MIT-licensed, see [LICENSE](LICENSE):
© 2026 Nuri Hodges (original Linux version) and © 2026 etozheluka (Windows
port). You may use, change and redistribute it, including commercially, as
long as you keep the LICENSE file with both copyright lines.

**Not included, installed separately, under their own licences:**

| component | owner / licence |
|---|---|
| VRoid Studio | pixiv Inc., VRoid Studio terms of use (free on Steam) |
| Tesseract OCR | Apache-2.0 |
| Python packages (`mcp`, `pillow`, `numpy`, `opencv-python-headless`, `pytesseract`) | each under its own open-source licence, installed by `uv sync` |

The screenshots in `docs/` show VRoid Studio's interface and come from the
upstream repository.

**Avatars you make** are governed by VRoid Studio's terms of use and by the
licence you write into the `.vrm` at export time. The export dialog's fields
become the file's metadata, which apps that load VRM files read and show:

| export field | what it controls |
|---|---|
| Avatar name, version, creators | who made it and which version it is |
| Avatar use permissions | who may *use* the avatar: only the creator, people you permit, or everyone |
| Content permissions | violent, sexual, political/religious, anti-social use |
| Commercial use | personal only, individuals, or individuals and companies |
| Redistribution / alterations | whether others may share the file or edited versions |
| Attribution | whether credit is required |

VRM 1.0 files carry the [VRM Public License](https://vrm.dev/licenses/1.0/)
with these settings. VRM 0.x files store a similar set of fields. Read both
VRoid's terms and the licence before you publish or sell an avatar.

This project is not affiliated with or endorsed by pixiv Inc. (VRoid) or
Anthropic (Claude). It only drives VRoid Studio's user interface, the same
way a person would.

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

What changed from upstream, in detail:

| upstream (Linux) | this port (Windows) |
|---|---|
| `hyprctl` window lookup, workspace 9, fullscreen | Win32 `EnumWindows`: a `UnityWndClass` window of `VRoidStudio.exe` (or titled `VRoid Studio…`); maximise; moved onto the primary monitor if off-screen |
| `grim` + layout/scale maths | `PIL.ImageGrab` of the client area; the process is per-monitor DPI aware, so image px = screen px everywhere |
| C virtual-pointer helper + X11 XTEST | `SendInput` via ctypes: absolute mouse over the virtual desktop, wheel, virtual keys, Unicode text |
| Wine save dialog, `Z:\` path, OCR for the Save button | native Save As dialog: the file name is set with `WM_SETTEXT`, read back, and Save pressed with `BM_CLICK` (typing fallback) |
| `session_env.py`, `native/`, `python-xlib` | removed |
| `vroid_release` returns to the previous workspace | refocuses the previously active window |

Issues and pull requests are welcome. Changes that would also help the Linux
version belong upstream at [nhodges/mcp-vroid](https://github.com/nhodges/mcp-vroid).
