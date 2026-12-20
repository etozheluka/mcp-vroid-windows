"""Find / launch / focus the VRoid Studio window through Win32 (ctypes).

Coordinates: the process is made per-monitor DPI aware on import, so every
rect Windows hands back, every capture pixel and every SendInput target is
the same *physical screen pixel* space. No scale factors anywhere.
"""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes as wt
from dataclasses import dataclass

STEAM_APPID = "1486350"
UNITY_CLASS = "UnityWndClass"
EXE_HINT = "vroidstudio"           # VRoidStudio.exe
TITLE_HINT = "vroid studio"
DIALOG_CLASS = "#32770"            # standard Windows dialog (Save As, message boxes)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def make_dpi_aware() -> None:
    """Per-monitor v2 so rects, captures and input share one pixel space."""
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):  # pre-1703 Windows
        ctypes.windll.shcore.SetProcessDpiAwareness(2)


make_dpi_aware()

EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = [EnumWindowsProc, wt.LPARAM]
user32.EnumChildWindows.argtypes = [wt.HWND, EnumWindowsProc, wt.LPARAM]
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.MonitorFromWindow.restype = wt.HANDLE
user32.MonitorFromRect.restype = wt.HANDLE
user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.SendMessageW.restype = ctypes.c_ssize_t
kernel32.OpenProcess.restype = wt.HANDLE


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT),
                ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]


# --- small Win32 helpers ----------------------------------------------------

def _text(hwnd) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _class(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _pid(hwnd) -> int:
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _exe(pid: int) -> str:
    h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(h)


def _top_windows() -> list:
    out = []

    @EnumWindowsProc
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            out.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    return out


def child_windows(hwnd) -> list:
    out = []

    @EnumWindowsProc
    def cb(h, _):
        out.append(h)
        return True

    user32.EnumChildWindows(hwnd, cb, 0)
    return out


def client_rect(hwnd) -> tuple[int, int, int, int]:
    """(x, y, w, h) of the client area in screen pixels."""
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, r.right - r.left, r.bottom - r.top


def window_rect(hwnd) -> tuple[int, int, int, int]:
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def monitor_rect(hwnd, work: bool = False) -> tuple[int, int, int, int]:
    """(x, y, w, h) of the monitor the window is (mostly) on; `work` leaves
    out the taskbar."""
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, 2), ctypes.byref(mi))
    r = mi.rcWork if work else mi.rcMonitor
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def virtual_screen() -> tuple[int, int, int, int]:
    """(x, y, w, h) of the whole multi-monitor desktop."""
    g = user32.GetSystemMetrics
    return g(76), g(77), g(78), g(79)


def get_text(hwnd) -> str:
    """WM_GETTEXT - reads a control in another process (an Edit box)."""
    n = user32.SendMessageW(hwnd, 0x000E, 0, 0)  # WM_GETTEXTLENGTH
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.SendMessageW(hwnd, 0x000D, n + 1, ctypes.addressof(buf))  # WM_GETTEXT
    return buf.value


def set_text(hwnd, text: str) -> None:
    buf = ctypes.create_unicode_buffer(text)
    user32.SendMessageW(hwnd, 0x000C, 0, ctypes.addressof(buf))  # WM_SETTEXT


# --- the VRoid window -------------------------------------------------------

@dataclass
class Window:
    address: str      # hwnd as hex, kept under the upstream field name
    cls: str
    title: str
    x: int            # client area, screen pixels
    y: int
    w: int
    h: int
    pid: int
    exe: str
    focused: bool
    maximized: bool = False

    @property
    def hwnd(self) -> int:
        return int(self.address, 16)

    @property
    def geometry(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.w, self.h)

    def to_layout(self, x: float, y: float) -> tuple[float, float]:
        """Window-relative point -> screen point."""
        return (self.x + x, self.y + y)


def looks_like_vroid(cls: str, title: str, exe: str) -> bool:
    """A Unity window that is VRoid by exe name or title. A browser tab
    called 'VRoid Studio' has the wrong class, so it never matches."""
    if cls != UNITY_CLASS:
        return False
    return (EXE_HINT in os.path.basename(exe).lower()
            or title.lower().startswith(TITLE_HINT))


def _mk(hwnd) -> Window:
    pid = _pid(hwnd)
    x, y, w, h = client_rect(hwnd)
    return Window(address=hex(hwnd), cls=_class(hwnd), title=_text(hwnd),
                  x=x, y=y, w=w, h=h, pid=pid, exe=_exe(pid),
                  focused=user32.GetForegroundWindow() == hwnd,
                  maximized=bool(user32.IsZoomed(hwnd)))


def find_window() -> Window | None:
    """Return the VRoid Studio main window, or None. Never matches anything else."""
    for hwnd in _top_windows():
        cls = _class(hwnd)
        if cls == UNITY_CLASS and looks_like_vroid(cls, _text(hwnd), _exe(_pid(hwnd))):
            return _mk(hwnd)
    return None


def is_vroid_focused() -> bool:
    """True when the foreground window belongs to the VRoid process - the
    main window or one of its own dialogs (the Save As dialog is one)."""
    win = find_window()
    fg = user32.GetForegroundWindow()
    return bool(win and fg and _pid(fg) == win.pid)


def assert_vroid_focused() -> None:
    if not is_vroid_focused():
        fg = user32.GetForegroundWindow()
        raise RuntimeError(
            "refusing to act: focused window is not VRoid Studio "
            f"(class={_class(fg)!r} title={_text(fg)!r})"
        )


def foreground() -> int:
    return user32.GetForegroundWindow() or 0


def describe(hwnd: int) -> dict:
    return {"hwnd": hex(hwnd), "class": _class(hwnd), "title": _text(hwnd)}


def dialogs() -> list[int]:
    """Visible standard dialogs owned by the VRoid process (Save As, ...)."""
    win = find_window()
    if win is None:
        return []
    return [h for h in _top_windows()
            if _class(h) == DIALOG_CLASS and _pid(h) == win.pid]


def launch() -> None:
    os.startfile(f"steam://rungameid/{STEAM_APPID}")


def kill() -> None:
    """Force-quit VRoid Studio (unsaved work is lost)."""
    win = find_window()
    if win is None:
        return
    h = kernel32.OpenProcess(0x0001, False, win.pid)  # PROCESS_TERMINATE
    if h:
        kernel32.TerminateProcess(h, 1)
        kernel32.CloseHandle(h)


def wait_for_window(timeout: float = 180.0, poll: float = 2.0) -> Window:
    deadline = time.time() + timeout
    while time.time() < deadline:
        w = find_window()
        if w and w.w > 200 and w.h > 200:
            return w
        time.sleep(poll)
    raise TimeoutError(f"VRoid Studio window did not appear within {timeout}s")


def launch_and_wait(timeout: float = 240.0) -> Window:
    w = find_window()
    if w:
        return w
    launch()
    return wait_for_window(timeout)


def on_screen(rect: tuple[int, int, int, int]) -> bool:
    """True if the rect overlaps any monitor."""
    x, y, w, h = rect
    r = wt.RECT(x, y, x + w, y + h)
    return bool(user32.MonitorFromRect(ctypes.byref(r), 0))  # DEFAULTTONULL


def bring_on_screen(win: Window) -> None:
    """A window that opened off every monitor goes to the primary one."""
    if on_screen(window_rect(win.hwnd)):
        return
    user32.ShowWindow(win.hwnd, 9)  # SW_RESTORE
    user32.SetWindowPos(win.hwnd, 0, 40, 40, 0, 0, 0x0001 | 0x0004)  # NOSIZE|NOZORDER
    time.sleep(0.3)


def focus_hwnd(hwnd: int) -> bool:
    """SetForegroundWindow, borrowing the current foreground thread's input
    state so Windows' focus-stealing rules let it through."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    fg = user32.GetForegroundWindow()
    me = kernel32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = bool(other and other != me and user32.AttachThreadInput(me, other, True))
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(me, other, False)
    time.sleep(0.25)
    return user32.GetForegroundWindow() == hwnd


def focus(win: Window | None = None) -> Window:
    win = win or find_window()
    if win is None:
        raise RuntimeError("VRoid Studio window not found")
    if not is_vroid_focused():
        focus_hwnd(win.hwnd)
    return find_window() or win


def split_rect(work: tuple[int, int, int, int], side: str,
               frac: float) -> tuple[int, int, int, int]:
    """The `frac` share of a work area on `side` ('left' or 'right')."""
    x, y, w, h = work
    ww = int(w * frac)
    return (x if side == "left" else x + w - ww, y, ww, h)


def place(win: Window | None = None) -> Window:
    """Give VRoid a stable geometry, so every coordinate read off a capture
    stays valid: maximised by default, or one side of the screen with
    MCP_VROID_PLACE=left|right (share MCP_VROID_SPLIT, default 0.6) so the
    rest of the screen stays visible."""
    win = focus(win)
    side = os.environ.get("MCP_VROID_PLACE", "max").lower()
    if side not in ("left", "right"):
        if not win.maximized:
            user32.ShowWindow(win.hwnd, 3)  # SW_MAXIMIZE
            time.sleep(0.6)
        return find_window() or win
    work = monitor_rect(win.hwnd, work=True)
    # Leave a layout the user (or Windows Snap) already made: moving a
    # snapped window again pops up Snap Assist, which steals the foreground.
    if not win.maximized and already_on_side(win.geometry, work, side):
        return win
    want = split_rect(work, side, float(os.environ.get("MCP_VROID_SPLIT", "0.6")))
    if win.maximized:
        user32.ShowWindow(win.hwnd, 9)  # SW_RESTORE
    user32.SetWindowPos(win.hwnd, 0, *want, 0x0004)  # NOZORDER
    time.sleep(0.6)
    return find_window() or win


MIN_SPLIT_W = 1200   # two fixed-width side panels plus a usable viewport


def already_on_side(client: tuple[int, int, int, int],
                    work: tuple[int, int, int, int], side: str) -> bool:
    """Client area hugs `side` of the work area, is full height and wide
    enough for VRoid's panels (small slack for invisible borders)."""
    x, y, w, h = client
    wx, wy, ww, wh = work
    edge = abs(x - wx) <= 40 if side == "left" else abs((x + w) - (wx + ww)) <= 40
    return edge and w >= MIN_SPLIT_W and h >= wh * 0.9


def prepare(timeout: float = 240.0) -> Window:
    """Launch if needed, bring on-screen, focus, place, check focus."""
    win = launch_and_wait(timeout)
    bring_on_screen(win)
    win = place(win)
    assert_vroid_focused()
    return win
