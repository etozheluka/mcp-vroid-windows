"""GUI-automation driver for VRoid Studio on Windows.

The loop is: capture (Pillow ImageGrab) -> locate (tesseract OCR / cv2
template match) -> act (Win32 SendInput for mouse and keyboard)
-> capture again.

Ported from the Linux/Hyprland driver in nhodges/mcp-vroid.
"""
from .paths import CAPTURES, OUT  # noqa: F401
