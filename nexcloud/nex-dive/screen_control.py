"""Explicit, local-only primary-screen preview and click controls for Windows."""
from __future__ import annotations

import platform

ALLOWED_KEYS = {"ENTER": 0x0D, "ESC": 0x1B, "TAB": 0x09, "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28}


def validate_key(key: str) -> str:
    normalized = str(key).strip().upper()
    if normalized not in ALLOWED_KEYS:
        raise ValueError("Only Enter, Esc, Tab, and arrow keys are allowed.")
    return normalized


def map_preview_to_screen(
    x: int, y: int, preview_width: int, preview_height: int,
    screen_width: int, screen_height: int,
) -> tuple[int, int]:
    """Map preview coordinates to primary-screen pixels, clamped to bounds."""
    if min(preview_width, preview_height, screen_width, screen_height) <= 0:
        raise ValueError("Screen and preview dimensions must be positive.")
    if not (0 <= x < preview_width and 0 <= y < preview_height):
        raise ValueError("Click is outside the preview.")
    sx = min(screen_width - 1, int(x * screen_width / preview_width))
    sy = min(screen_height - 1, int(y * screen_height / preview_height))
    return sx, sy


def set_process_dpi_awareness() -> None:
    """Make screenshot pixels and Windows pointer coordinates use the same scale."""
    if platform.system() != "Windows":
        return
    import ctypes
    user32 = ctypes.windll.user32
    try:
        if not user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            user32.SetProcessDPIAware()
    except AttributeError:
        user32.SetProcessDPIAware()


def capture_primary_screen():
    """Capture only when called by the visible UI; never writes or transmits the image."""
    if platform.system() != "Windows":
        raise OSError("Screen preview is currently supported on Windows only.")
    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise RuntimeError("Pillow is required. Run: py -m pip install -r requirements.txt") from exc
    return ImageGrab.grab(all_screens=False)


def click_primary_screen(x: int, y: int, *, enabled: bool) -> None:
    """Click one primary-screen pixel only after the visible UI explicitly enables control."""
    if not enabled:
        raise PermissionError("Enable screen control in the visible NEX DIVE window first.")
    if platform.system() != "Windows":
        raise OSError("Mouse control is currently supported on Windows only.")
    import ctypes
    user32 = ctypes.windll.user32
    width, height = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError("Click coordinates are outside the primary screen.")
    if not user32.SetCursorPos(int(x), int(y)):
        raise OSError("Could not move the cursor.")
    user32.mouse_event(0x0002, 0, 0, 0, 0)  # left button down
    user32.mouse_event(0x0004, 0, 0, 0, 0)  # left button up



def press_key(key: str, *, enabled: bool) -> None:
    """Send one allowlisted key only while visible screen control is enabled."""
    if not enabled:
        raise PermissionError("Enable screen control in the visible NEX DIVE window first.")
    if platform.system() != "Windows":
        raise OSError("Keyboard control is currently supported on Windows only.")
    normalized = validate_key(key)
    import ctypes
    user32 = ctypes.windll.user32
    vk = ALLOWED_KEYS[normalized]
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, 0x0002, 0)



def start_windows_voice_typing() -> None:
    """Open Windows' own voice-typing UI; NEX DIVE does not access the microphone."""
    if platform.system() != "Windows":
        raise OSError("Windows voice typing is available only on Windows 11.")
    import ctypes
    user32 = ctypes.windll.user32
    vk_lwin, vk_h, keyup = 0x5B, 0x48, 0x0002
    user32.keybd_event(vk_lwin, 0, 0, 0)
    user32.keybd_event(vk_h, 0, 0, 0)
    user32.keybd_event(vk_h, 0, keyup, 0)
    user32.keybd_event(vk_lwin, 0, keyup, 0)
