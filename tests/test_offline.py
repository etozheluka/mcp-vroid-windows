"""Tests that run without VRoid Studio: coordinate maths, file guards, the
input guard, and locating widgets in the repo's own screenshots."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import pytest
from PIL import Image

from mcp_vroid.driver import input as I
from mcp_vroid.driver import locate as L
from mcp_vroid.driver import window as W
from mcp_vroid.driver.capture import Shot
from mcp_vroid.driver.paths import check_glb, new_file, tesseract

DOCS = Path(__file__).resolve().parent.parent / "docs"


# --- coordinates -------------------------------------------------------------

@pytest.mark.parametrize("vs", [
    (0, 0, 1920, 1080),
    (0, 0, 2560, 1440),
    (-1920, 0, 4480, 1440),      # second monitor left of the primary
    (0, -1080, 3840, 2160),
])
def test_to_absolute_lands_on_the_same_pixel(vs):
    vx, vy, vw, vh = vs
    for x in [vx, vx + 1, vx + vw // 3, vx + vw // 2, vx + vw - 1]:
        for y in [vy, vy + vh // 2, vy + vh - 1]:
            nx, ny = I.to_absolute(x, y, vs)
            assert 0 <= nx <= 65535 and 0 <= ny <= 65535
            # how Windows maps normalised units back to pixels
            assert vx + nx * vw // 65536 == x
            assert vy + ny * vh // 65536 == y


def test_shot_image_to_screen_and_crop():
    s = Shot(Image.new("RGB", (100, 50)), Path("x.png"), 300, 200)
    assert s.to_layout(10, 20) == (310, 220)
    c = s.crop((10, 5, 60, 45))
    assert (c.ox, c.oy, c.size) == (310, 205, (50, 40))
    assert c.to_layout(0, 0) == s.to_layout(10, 5)


def test_virtual_screen_is_sane():
    x, y, w, h = W.virtual_screen()
    assert w > 0 and h > 0


# --- window matching ------------------------------------------------------------

def test_looks_like_vroid():
    exe = r"D:\SteamLibrary\steamapps\common\VRoidStudio\VRoidStudio.exe"
    assert W.looks_like_vroid("UnityWndClass", "VRoid Studio v2.x", exe)
    assert W.looks_like_vroid("UnityWndClass", "", exe)
    assert W.looks_like_vroid("UnityWndClass", "VRoid Studio", r"C:\x\other.exe")
    assert not W.looks_like_vroid("Chrome_WidgetWin_1", "VRoid Studio - Chrome", exe)
    assert not W.looks_like_vroid("UnityWndClass", "Some Game", r"C:\g\game.exe")


# --- keys ----------------------------------------------------------------------------

def test_vk_for():
    assert I.vk_for("Return") == (0x0D, False)
    assert I.vk_for("enter") == (0x0D, False)
    assert I.vk_for("BackSpace") == (0x08, False)
    assert I.vk_for("s") == (ord("S"), False)
    assert I.vk_for("F5") == (0x74, False)
    with pytest.raises(ValueError):
        I.vk_for("NoSuchKey")


# --- input guard -------------------------------------------------------------------

def test_guard_refuses_when_vroid_is_not_in_front(monkeypatch):
    monkeypatch.setattr(W, "is_vroid_focused", lambda: False)
    I.reset_ops()
    with pytest.raises(RuntimeError, match="not VRoid"):
        I.click(10, 10, space="layout")


def test_operation_cap(monkeypatch):
    monkeypatch.setattr(I, "_SAFE", False)
    monkeypatch.setattr(I, "MAX_OPS", 3)
    I.reset_ops()
    for _ in range(3):
        I._guard()
    with pytest.raises(RuntimeError, match="operation cap"):
        I._guard()
    I.reset_ops()
    I._guard()


# --- file guards ---------------------------------------------------------------------

def test_new_file_relative_suffix_and_no_overwrite(tmp_path):
    p = new_file("yoru", ".vrm", base=tmp_path)
    assert p == (tmp_path / "yoru.vrm").resolve()
    assert new_file("a/b/yoru.VRM", ".vrm", base=tmp_path).name == "yoru.VRM"
    assert (tmp_path / "a/b").is_dir()
    assert new_file(tmp_path / "x.v1", ".vrm").name == "x.v1.vrm"
    p.write_bytes(b"old")
    with pytest.raises(FileExistsError):
        new_file("yoru", ".vrm", base=tmp_path)
    with pytest.raises(FileExistsError):
        new_file(p, ".vrm")
    assert p.read_bytes() == b"old"


def _glb(js: dict, pad_to: int | None = None) -> bytes:
    body = json.dumps(js).encode()
    body += b" " * (-len(body) % 4)
    chunk = struct.pack("<I4s", len(body), b"JSON") + body
    total = 12 + len(chunk)
    return struct.pack("<4sII", b"glTF", 2, pad_to or total) + chunk


def test_check_glb(tmp_path):
    f = tmp_path / "a.vrm"
    f.write_bytes(_glb({"extensionsUsed": ["VRMC_vrm"], "extensions": {"VRMC_vrm": {}}}))
    assert check_glb(f)["vrm"] == "1.0"
    f.write_bytes(_glb({"extensions": {"VRM": {}}}))
    assert check_glb(f)["vrm"] == "0.0"

    f.write_bytes(_glb({"asset": {"version": "2.0"}}))
    with pytest.raises(ValueError, match="no VRM"):
        check_glb(f)
    assert check_glb(f, need_vrm=False)["vrm"] is None

    f.write_bytes(_glb({"extensions": {"VRM": {}}}, pad_to=99999))
    with pytest.raises(ValueError, match="truncated"):
        check_glb(f)
    f.write_bytes(b"PK\x03\x04" + b"\0" * 40)
    with pytest.raises(ValueError, match="not glTF"):
        check_glb(f)


# --- locating in the repo's screenshots ------------------------------------------------

def test_accent_buttons_found_in_hair_editor_screenshot():
    img = Image.open(DOCS / "hair-editor.png").convert("RGB")
    blobs = L.find_color_blobs(img)
    assert len(blobs) >= 2, "expected the two #0096FA pills"
    assert all(b.width > b.height for b in blobs)  # pills, not stripes
    top_right = [b for b in blobs if b.center[0] > img.width * 0.8
                 and b.center[1] < img.height * 0.15]
    assert top_right, blobs
    assert L.find_button(img) == blobs[0]


def test_no_accent_button_when_there_is_none():
    assert L.find_color_blobs(Image.new("RGB", (400, 300), (40, 40, 40))) == []


needs_tesseract = pytest.mark.skipif(
    not Path(tesseract()).exists(), reason=f"tesseract not installed at {tesseract()}")


@needs_tesseract
def test_ocr_finds_editor_tabs():
    img = Image.open(DOCS / "editor-parameters.png").convert("RGB")
    strip = (0, 0, int(img.width * 0.4), int(img.height * 0.04))
    for tab in ("Face", "Hairstyle", "Body"):
        m = L.find_text(img, tab, region=strip)
        assert m is not None, tab
        assert strip[0] <= m.center[0] <= strip[2]


@needs_tesseract
def test_ocr_finds_export_settings_caption():
    img = Image.open(DOCS / "export-vrm.png").convert("RGB")
    assert L.find_text(img, "Settings") is not None


# --- split-screen geometry ------------------------------------------------------------

def test_split_rect():
    assert W.split_rect((0, 0, 2560, 1400), "left", 0.6) == (0, 0, 1536, 1400)
    assert W.split_rect((0, 0, 2560, 1400), "right", 0.5) == (1280, 0, 1280, 1400)
    assert W.split_rect((-1920, 10, 1920, 1000), "right", 0.25) == (-480, 10, 480, 1000)


def test_anchors_match_upstream_when_full_size_and_hug_edges_when_split():
    from mcp_vroid.driver import actions as A
    full = Shot(Image.new("RGB", (2560, 1440)), Path("f.png"), 0, 0)
    assert abs(A._xr(full, 0.9785) - int(2560 * 0.9785)) <= 1
    assert abs(A._xl(full, 0.0094) - int(2560 * 0.0094)) <= 1
    assert A._xc(full, 0.5) == 1280
    # measured on VRoid 2.17.1, window 1520x1401: the Main Color hex box
    # spans x 1320-1503, the left rail icons sit at x ~24
    split = Shot(Image.new("RGB", (1520, 1401)), Path("s.png"), 0, 0)
    assert 1320 < A._xr(split, 0.9435) < 1503
    assert 15 < A._xl(split, 0.0094) < 35
    assert A._xc(split, 0.5) == 760


def test_already_on_side_keeps_a_snapped_layout():
    work = (0, 0, 2560, 1400)
    assert W.already_on_side((1, 31, 1278, 1370), work, "left")       # Windows half snap
    assert not W.already_on_side((1, 31, 1278, 1370), work, "right")
    assert W.already_on_side((1282, 31, 1278, 1370), work, "right")
    assert not W.already_on_side((1, 31, 900, 1370), work, "left")     # too narrow
    assert not W.already_on_side((300, 31, 1500, 1370), work, "left")  # floating
