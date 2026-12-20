"""Pointer + keyboard injection with Win32 SendInput (ctypes).

Mouse moves are absolute over the whole virtual desktop, so multi-monitor
setups work. Text is typed as Unicode (KEYEVENTF_UNICODE), which ignores the
keyboard layout and stays out of the IME's way; named keys and shortcuts are
real virtual-key presses.

Unity quirks handled here (documented by the macOS harness and others):
* clicks shorter than ~90 ms are dropped, so the button is held 100 ms;
* Ctrl+A does not select inside Unity text fields, so clear_field() uses
  End + Backspace instead.

Every input re-checks that VRoid owns the foreground window, and counts
against an operation cap (MCP_VROID_MAX_OPS, default 3000 per launch).

All public coordinates are *window-relative* px unless you pass
space="layout" (absolute screen px) or space="image" (needs the Shot).
"""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes as wt

from . import window as W

user32 = W.user32

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _U)]


user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wt.UINT

MOVE, ABSOLUTE, VIRTUALDESK = 0x0001, 0x8000, 0x4000
WHEEL, HWHEEL = 0x0800, 0x1000
BUTTON_FLAGS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010),
                "middle": (0x0020, 0x0040)}
BUTTONS = {"left": "left", "right": "right", "middle": "middle",
           1: "left", 2: "middle", 3: "right"}
KEYUP, UNICODE, EXTENDED = 0x0002, 0x0004, 0x0001

CLICK_HOLD = 0.10       # Unity drops clicks shorter than ~90 ms
_SAFE = True            # verify VRoid focus before every action
MAX_OPS = int(os.environ.get("MCP_VROID_MAX_OPS", "3000"))
_ops = 0


def set_safety(on: bool) -> None:
    global _SAFE
    _SAFE = on


def reset_ops() -> None:
    global _ops
    _ops = 0


def ops_used() -> int:
    return _ops


def _guard() -> None:
    global _ops
    if _ops >= MAX_OPS:
        raise RuntimeError(
            f"operation cap reached ({MAX_OPS} inputs since vroid_launch); "
            "call vroid_launch again to reset it, or raise MCP_VROID_MAX_OPS")
    _ops += 1
    if _SAFE:
        W.assert_vroid_focused()


def _send(*inputs: INPUT) -> None:
    arr = (INPUT * len(inputs))(*inputs)
    if user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)) != len(inputs):
        raise OSError(ctypes.get_last_error(), "SendInput was blocked "
                      "(UIPI: is VRoid running as administrator?)")


def _mouse(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> INPUT:
    return INPUT(type=0, u=_U(mi=MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)))


def _key(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    return INPUT(type=1, u=_U(ki=KEYBDINPUT(vk, scan, flags, 0, 0)))


def to_absolute(x: float, y: float,
                vs: tuple[int, int, int, int]) -> tuple[int, int]:
    """Screen pixel -> SendInput's 0..65535 virtual-desktop units.

    Windows maps back with floor(n * width / 65536), so aim at the middle
    of the target pixel's band to land exactly on it.
    """
    vx, vy, vw, vh = vs
    nx = ((round(x) - vx) * 65536 + 32768) // vw
    ny = ((round(y) - vy) * 65536 + 32768) // vh
    return min(max(nx, 0), 65535), min(max(ny, 0), 65535)


def _resolve(x: float, y: float, space: str, shot=None) -> tuple[float, float]:
    if space == "layout":
        return x, y
    if space == "image":
        if shot is None:
            raise ValueError("space='image' needs shot=")
        return shot.to_layout(x, y)
    win = W.find_window()
    if win is None:
        raise RuntimeError("VRoid Studio window not found")
    return win.to_layout(x, y)


def _cursor() -> tuple[int, int]:
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def _move_abs(x: float, y: float) -> None:
    nx, ny = to_absolute(x, y, W.virtual_screen())
    _send(_mouse(MOVE | ABSOLUTE | VIRTUALDESK, nx, ny))


def _glide(x: float, y: float, steps: int, pause: float) -> None:
    cx, cy = _cursor()
    for i in range(1, steps + 1):
        t = i / steps
        _move_abs(cx + (x - cx) * t, cy + (y - cy) * t)
        time.sleep(pause)


# --- pointer ----------------------------------------------------------------

def move(x: float, y: float, space: str = "window", shot=None) -> None:
    _move_abs(*_resolve(x, y, space, shot))


def click(x: float, y: float, button: str = "left", space: str = "window",
          shot=None, settle: float = 0.35, moves: int = 3) -> None:
    """Glide (so hover states fire), then press, hold ~100 ms, release."""
    _guard()
    lx, ly = _resolve(x, y, space, shot)
    _glide(lx, ly, moves, 0.012)
    time.sleep(0.06)
    down, up = BUTTON_FLAGS[BUTTONS.get(button, "left")]
    _send(_mouse(down))
    time.sleep(CLICK_HOLD)
    _send(_mouse(up))
    time.sleep(settle)


def double_click(x: float, y: float, **kw) -> None:
    click(x, y, **kw)
    time.sleep(0.05)
    click(x, y, settle=kw.get("settle", 0.35))


def drag(x1: float, y1: float, x2: float, y2: float, button: str = "left",
         space: str = "window", shot=None, steps: int = 24,
         settle: float = 0.4) -> None:
    """Press at (x1,y1), glide to (x2,y2), release. Used for sliders."""
    _guard()
    ax, ay = _resolve(x1, y1, space, shot)
    bx, by = _resolve(x2, y2, space, shot)
    down, up = BUTTON_FLAGS[BUTTONS.get(button, "left")]
    _move_abs(ax, ay)
    time.sleep(0.12)
    _send(_mouse(down))
    time.sleep(0.12)
    _glide(bx, by, steps, 0.016)
    time.sleep(0.15)
    _send(_mouse(up))
    time.sleep(settle)


def _wheel(flag: int, ticks: int, x, y, space, shot, settle) -> None:
    _guard()
    if x is not None and y is not None:
        move(x, y, space, shot)
        time.sleep(0.2)
    for _ in range(abs(ticks)):
        _send(_mouse(flag, data=(120 if ticks > 0 else -120)))
        time.sleep(0.07)
    time.sleep(settle)


def scroll(ticks: int, x: float | None = None, y: float | None = None,
           space: str = "window", shot=None, settle: float = 0.3) -> None:
    """Wheel scroll. Negative = up/away, positive = down."""
    _wheel(WHEEL, -ticks, x, y, space, shot, settle)   # Windows: +120 is up


def hscroll(ticks: int, x: float | None = None, y: float | None = None,
            space: str = "window", shot=None, settle: float = 0.3) -> None:
    """Horizontal wheel. Negative = left, positive = right."""
    _wheel(HWHEEL, ticks, x, y, space, shot, settle)


# --- keyboard ---------------------------------------------------------------

VK = {
    "return": 0x0D, "enter": 0x0D, "escape": 0x1B, "esc": 0x1B, "tab": 0x09,
    "backspace": 0x08, "delete": 0x2E, "insert": 0x2D, "space": 0x20,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "prior": 0x21,
    "pagedown": 0x22, "next": 0x22,
    "ctrl": 0x11, "control": 0x11, "control_l": 0x11, "shift": 0x10,
    "shift_l": 0x10, "alt": 0x12, "alt_l": 0x12, "super": 0x5B, "win": 0x5B,
    "meta": 0x5B, "super_l": 0x5B,
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
}
_EXTENDED_VKS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B}


def vk_for(name: str) -> tuple[int, bool]:
    """(virtual-key, needs_shift) for a key name ('Return', 'a', '#', 'F5')."""
    low = name.lower()
    if low in VK:
        return VK[low], False
    if len(name) == 1:
        if name.isalnum() and name.isascii():
            return ord(name.upper()), False
        r = user32.VkKeyScanW(ord(name))
        if r != -1 and r & 0xFF != 0xFF:
            return r & 0xFF, bool(r & 0x100)
    raise ValueError(f"no virtual key for {name!r}")


def _vk_input(vk: int, up: bool) -> INPUT:
    flags = (KEYUP if up else 0) | (EXTENDED if vk in _EXTENDED_VKS else 0)
    return _key(vk=vk, flags=flags)


def _tap(vk: int, mods: list[int], hold: float = 0.03) -> None:
    for m in mods:
        _send(_vk_input(m, False))
    _send(_vk_input(vk, False))
    time.sleep(hold)
    _send(_vk_input(vk, True))
    for m in reversed(mods):
        _send(_vk_input(m, True))


def type_text(text: str, delay_ms: int = 22) -> None:
    """Type a literal string into the focused widget as Unicode keystrokes."""
    _guard()
    for ch in text:
        if ch == "\n":
            _tap(VK["return"], [])
        else:
            units = ch.encode("utf-16-le")
            codes = [int.from_bytes(units[i:i + 2], "little")
                     for i in range(0, len(units), 2)]
            _send(*[_key(scan=c, flags=UNICODE) for c in codes])
            _send(*[_key(scan=c, flags=UNICODE | KEYUP) for c in codes])
        time.sleep(delay_ms / 1000.0)
    time.sleep(0.15)


def key(name: str, mods: list[str] | None = None, times: int = 1) -> None:
    """Press a named key: Return, Escape, Tab, BackSpace, a, ... with mods."""
    _guard()
    vk, need_shift = vk_for(name)
    mod_vks = [vk_for(m)[0] for m in (mods or [])]
    if need_shift and VK["shift"] not in mod_vks:
        mod_vks.append(VK["shift"])
    for _ in range(times):
        _tap(vk, mod_vks)
        time.sleep(0.06)
    time.sleep(0.12)


def clear_field(max_chars: int = 32) -> None:
    """Empty the focused text field. Ctrl+A does not select in Unity fields,
    so go to the end and backspace over everything."""
    key("End")
    key("BackSpace", times=max_chars)


def hotkey(combo: str) -> None:
    """'ctrl+shift+s' -> modifier-held keypress."""
    *mods, k = combo.split("+")
    key(k, mods=mods)
