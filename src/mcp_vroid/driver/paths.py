"""Where the driver writes its artifacts, finds tesseract, and the file guards.

    MCP_VROID_CAPTURES   screenshots     default Documents\\mcp-vroid\\captures
    MCP_VROID_OUT        exported files  default Documents\\mcp-vroid\\out

Not %LOCALAPPDATA%: a packaged (MSIX) client such as the Claude desktop app
redirects its children's writes there into its own private folder, so files
would land somewhere the user never looks.
    MCP_VROID_TESSERACT  tesseract.exe   default the UB-Mannheim install path, then PATH
"""
from __future__ import annotations

import os
import shutil
import struct
from pathlib import Path

DEFAULT_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _state_home() -> Path:
    return Path.home() / "Documents"


def _dir(env: str, default: Path) -> Path:
    p = Path(os.environ.get(env) or default).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p


CAPTURES = _dir("MCP_VROID_CAPTURES", _state_home() / "mcp-vroid/captures")
OUT = _dir("MCP_VROID_OUT", _state_home() / "mcp-vroid/out")


def tesseract() -> str:
    """Path of tesseract.exe; the env var wins, then the default install, then PATH."""
    env = os.environ.get("MCP_VROID_TESSERACT")
    if env:
        return env
    if Path(DEFAULT_TESSERACT).exists():
        return DEFAULT_TESSERACT
    return shutil.which("tesseract") or DEFAULT_TESSERACT


# --- file guards -------------------------------------------------------------

def new_file(path: str | Path, suffix: str, base: Path | None = None) -> Path:
    """Absolute path for a file we are about to create; refuses to overwrite.

    A relative path lands under `base` (the out dir). The suffix is forced,
    because VRoid's dialog would append it anyway and the existence check
    must look at the real name.
    """
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = (base or OUT) / p
    if p.suffix.lower() != suffix.lower():
        p = p.with_name(p.name + suffix) if p.suffix else p.with_suffix(suffix)
    p = p.resolve()
    if p.exists():
        raise FileExistsError(f"refusing to overwrite existing file {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def check_glb(path: str | Path, need_vrm: bool = True) -> dict:
    """Check that a file is a binary glTF 2.0 (what .vrm is) and, by default,
    that its JSON chunk declares a VRM extension. Raises ValueError if not."""
    data = Path(path).read_bytes()
    if len(data) < 20:
        raise ValueError(f"{path}: {len(data)} bytes, too short for glTF")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError(f"{path}: header {magic!r}, not glTF")
    if version != 2:
        raise ValueError(f"{path}: glTF version {version}, expected 2")
    if length != len(data):
        raise ValueError(f"{path}: header says {length} bytes, file has {len(data)} "
                         "(truncated or still being written)")
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    if chunk_type != b"JSON":
        raise ValueError(f"{path}: first chunk {chunk_type!r}, expected JSON")
    js = data[20:20 + chunk_len]
    vrm = "1.0" if b'"VRMC_vrm"' in js else "0.0" if b'"VRM"' in js else None
    if need_vrm and vrm is None:
        raise ValueError(f"{path}: glTF has no VRM extension")
    return {"glb_version": version, "bytes": len(data), "vrm": vrm}
