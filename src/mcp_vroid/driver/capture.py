"""Screenshot the VRoid window with Pillow's ImageGrab and hand back a Shot.

Coordinates: the process is per-monitor DPI aware (see window.py), so image
pixels ARE screen pixels; `scale` stays 1.0. A Shot carries its screen
origin so callers can hand OCR pixel coords straight back to input.click().
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageGrab

from . import window as W
from .paths import CAPTURES


def next_capture_path(tag: str = "") -> Path:
    n = 0
    for p in CAPTURES.glob("[0-9][0-9][0-9]*.png"):
        try:
            n = max(n, int(p.name[:3]))
        except ValueError:
            pass
    name = f"{n + 1:03d}" + (f"-{tag}" if tag else "") + ".png"
    return CAPTURES / name


@dataclass
class Shot:
    image: Image.Image
    path: Path
    ox: int          # region origin x, screen px
    oy: int
    scale: float = 1.0   # image px per screen px (1.0: DPI-aware process)

    @property
    def size(self):
        return self.image.size

    def to_window(self, px: float, py: float) -> tuple[float, float]:
        """Image pixel -> window-relative screen px."""
        return (px / self.scale, py / self.scale)

    def to_layout(self, px: float, py: float) -> tuple[float, float]:
        """Image pixel -> absolute screen px."""
        return (self.ox + px / self.scale, self.oy + py / self.scale)

    def crop(self, box) -> "Shot":
        l, t, r, b = box
        return Shot(self.image.crop(box), self.path,
                    int(self.ox + l / self.scale), int(self.oy + t / self.scale),
                    self.scale)


def grab_region(x: int, y: int, w: int, h: int, tag: str = "",
                path: Path | None = None) -> Shot:
    path = path or next_capture_path(tag)
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True).convert("RGB")
    img.save(path)
    return Shot(img, path, x, y, 1.0)


def grab_window(win: W.Window | None = None, tag: str = "") -> Shot:
    win = win or W.find_window()
    if win is None:
        raise RuntimeError("VRoid Studio window not found")
    return grab_region(*win.geometry, tag=tag)


def grab_screen(tag: str = "") -> Shot:
    """The whole monitor VRoid is on (the Save As dialog is its own window)."""
    win = W.find_window()
    rect = W.monitor_rect(win.hwnd) if win else W.virtual_screen()
    return grab_region(*rect, tag=tag)
