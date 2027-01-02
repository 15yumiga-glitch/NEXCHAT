"""Explicit local screen and keyboard controls for Windows.

Keyboard input accepts user-specified single keys and chords, but never free-form
text injection. Actions still require an explicitly selected visible window and
a confirmation in the desktop UI.
"""
from __future__ import annotations

import platform
import re

SPECIAL_KEYS = {
    "ENTER": 0x0D, "RETURN": 0x0D, "ESC": 0x1B, "ESCAPE": 0x1B,
    "TAB": 0x09, "SPACE": 0x20, "BACKSPACE": 0x08, "DELETE": 0x2E,
    "DEL": 0x2E, "INSERT": 0x2D, "HOME": 0x24, "END": 0x23,
    "PAGEUP": 0x21, "PAGEDOWN": 0x22, "UP": 0x26, "DOWN": 0x28,
    "LEFT": 0x25, "RIGHT": 0x27, "CAPSLOCK": 0x14, "PRINTSCREEN": 0x2C,
    "PAUSE": 0x13, "NUMLOCK": 0x90, "SCROLLLOCK": 0x91, "APPS": 0x5D,
    "NUMPAD0": 0x60, "NUMPAD1": 0x61, "NUMPAD2": 0x62, "NUMPAD3": 0x63,
    "NUMPAD4": 0x64, "NUMPAD5": 0x65, "NUMPAD6": 0x66, "NUMPAD7": 0x67,
    "NUMPAD8": 0x68, "NUMPAD9": 0x69, "MULTIPLY": 0x6A, "ADD": 0x6B,
    "SUBTRACT": 0x6D, "DECIMAL": 0x6E, "DIVIDE": 0x6F,
    "HANGUL": 0x15, "HANJA": 0x19,
    "VOLUME_MUTE": 0xAD, "VOLUME_DOWN": 0xAE, "VOLUME_UP": 0xAF,
    "MEDIA_NEXT": 0xB0, "MEDIA_PREVIOUS": 0xB1, "MEDIA_STOP": 0xB2,
    "MEDIA_PLAY_PAUSE": 0xB3,
}
MODIFIER_VKS = {"CTRL": 0x11, "ALT": 0x12, "SHIFT": 0x10, "WIN": 0x5B}
MODIFIER_ALIASES = {
    "CONTROL": "CTRL", "CONTROLKEY": "CTRL", "컨트롤": "CTRL", "컨트롤키": "CTRL", "Ctrl": "CTRL",
    "알트": "ALT", "알트키": "ALT", "Alt": "ALT",
    "시프트": "SHIFT", "쉬프트": "SHIFT", "Shift": "SHIFT",
    "윈도우": "WIN", "윈도우키": "WIN", "Win": "WIN",
}
KEY_ALIASES = {
    "엔터": "ENTER", "엔터키": "ENTER", "리턴": "ENTER",
    "이스케이프": "ESC", "이스케이프키": "ESC", "탭": "TAB", "탭키": "TAB",
    "스페이스": "SPACE", "스페이스바": "SPACE", "백스페이스": "BACKSPACE",
    "삭제": "DELETE", "딜리트": "DELETE", "인서트": "INSERT",
    "한영": "HANGUL", "한글": "HANGUL", "한자": "HANJA",
    "음소거": "VOLUME_MUTE", "볼륨업": "VOLUME_UP", "볼륨다운": "VOLUME_DOWN",
    "다음곡": "MEDIA_NEXT", "이전곡": "MEDIA_PREVIOUS", "재생정지": "MEDIA_PLAY_PAUSE",
    "홈": "HOME", "엔드": "END", "페이지업": "PAGEUP", "페이지다운": "PAGEDOWN",
    "위쪽": "UP", "위 화살표": "UP", "아래쪽": "DOWN", "아래 화살표": "DOWN",
    "왼쪽": "LEFT", "왼쪽 화살표": "LEFT", "오른쪽": "RIGHT", "오른쪽 화살표": "RIGHT",
}
KOREAN_LETTER_NAMES = {
    "에이": "A", "비": "B", "씨": "C", "디": "D", "이": "E", "에프": "F",
    "지": "G", "에이치": "H", "아이": "I", "제이": "J", "케이": "K",
    "엘": "L", "엠": "M", "엔": "N", "오": "O", "피": "P", "큐": "Q",
    "알": "R", "에스": "S", "티": "T", "유": "U", "브이": "V",
    "더블유": "W", "엑스": "X", "와이": "Y", "제트": "Z",
}
BLOCKED_CHORDS = {"CTRL+ALT+DELETE", "ALT+CTRL+DELETE", "WIN+L"}


def validate_key(key: str) -> str:
    """Return a normalized user-specified key or chord.

    Accepts A-Z, 0-9, F1-F24, common navigation/editing keys, punctuation,
    and chords containing CTRL/ALT/SHIFT/WIN plus exactly one non-modifier.
    """
    if not isinstance(key, str):
        raise ValueError("KEY_MUST_BE_TEXT")
    raw = key.strip()
    if not raw or len(raw) > 32:
        raise ValueError("KEY_REQUIRED")
    raw = re.sub(r"\s*\+\s*", "+", raw)
    raw = re.sub(r"\s+", " ", raw).strip()
    raw = re.sub(r"에프\s*([0-9]{1,2})", lambda match: "F" + match.group(1), raw)
    raw = re.sub(r"(?:NUMPAD|넘패드|넘버패드)\s*([0-9])", lambda match: "NUMPAD" + match.group(1), raw, flags=re.IGNORECASE)
    for alias, canonical in MODIFIER_ALIASES.items():
        raw = re.sub(rf"(?<![A-Za-z가-힣]){re.escape(alias)}(?![A-Za-z가-힣])", canonical, raw, flags=re.IGNORECASE)
    all_key_aliases = {**KEY_ALIASES, **KOREAN_LETTER_NAMES}
    for alias, canonical in sorted(all_key_aliases.items(), key=lambda item: len(item[0]), reverse=True):
        raw = raw.replace(alias, canonical)
    raw = re.sub(r"\s+", "+", raw.upper())
    canonical_aliases = {"RETURN": "ENTER", "ESCAPE": "ESC", "DEL": "DELETE"}
    parts = [canonical_aliases.get(part, part) for part in raw.split("+") if part]
    if not parts or len(parts) > 4 or len(set(parts)) != len(parts):
        raise ValueError("INVALID_KEY_CHORD")
    if len(parts) == 1 and parts[0] in MODIFIER_VKS:
        return parts[0]

    modifiers = [part for part in parts if part in MODIFIER_VKS]
    regular = [part for part in parts if part not in MODIFIER_VKS]
    if len(regular) != 1:
        raise ValueError("ONE_NON_MODIFIER_KEY_REQUIRED")
    base = regular[0]
    valid_base = (
        base in SPECIAL_KEYS
        or bool(re.fullmatch(r"F(?:[1-9]|1[0-9]|2[0-4])", base))
        or bool(re.fullmatch(r"NUMPAD[0-9]", base))
        or bool(re.fullmatch(r"[A-Z0-9]", base))
        or (len(base) == 1 and base.isascii() and not base.isspace() and not base.isalnum())
    )
    if not valid_base:
        raise ValueError("UNSUPPORTED_KEY")
    canonical_order = [name for name in ("CTRL", "ALT", "SHIFT", "WIN") if name in modifiers]
    normalized = "+".join(canonical_order + [base])
    modifier_set = set(modifiers)
    if (
        normalized in BLOCKED_CHORDS
        or (base == "DELETE" and {"CTRL", "ALT"}.issubset(modifier_set))
        or (base == "L" and "WIN" in modifier_set)
    ):
        raise ValueError("SYSTEM_CRITICAL_CHORD_BLOCKED")
    return normalized


def key_virtual_code(key: str) -> tuple[int, list[int]]:
    """Resolve a normalized key to a Windows virtual key plus implicit modifiers."""
    normalized = validate_key(key)
    parts = normalized.split("+")
    if len(parts) == 1 and parts[0] in MODIFIER_VKS:
        return MODIFIER_VKS[parts[0]], []
    base = parts[-1]
    implicit_modifiers = []
    if base in SPECIAL_KEYS:
        vk = SPECIAL_KEYS[base]
    elif re.fullmatch(r"F(?:[1-9]|1[0-9]|2[0-4])", base):
        vk = 0x70 + int(base[1:]) - 1
    elif re.fullmatch(r"NUMPAD[0-9]", base):
        vk = 0x60 + int(base[-1])
    elif re.fullmatch(r"[A-Z0-9]", base):
        vk = ord(base)
    else:
        if platform.system() != "Windows":
            raise OSError("Character key mapping is available on Windows only.")
        import ctypes
        mapped = ctypes.windll.user32.VkKeyScanW(ord(base))
        if mapped == -1:
            raise ValueError("KEY_NOT_MAPPABLE")
        vk = mapped & 0xFF
        shift_state = (mapped >> 8) & 0xFF
        if shift_state & 1:
            implicit_modifiers.append(MODIFIER_VKS["SHIFT"])
        if shift_state & 2:
            implicit_modifiers.append(MODIFIER_VKS["CTRL"])
        if shift_state & 4:
            implicit_modifiers.append(MODIFIER_VKS["ALT"])
    explicit = [MODIFIER_VKS[item] for item in parts[:-1]]
    modifiers = list(dict.fromkeys(explicit + implicit_modifiers))
    return vk, modifiers


EXTENDED_KEYS = {
    SPECIAL_KEYS[name] for name in
    ("DELETE", "INSERT", "HOME", "END", "PAGEUP", "PAGEDOWN", "UP", "DOWN", "LEFT", "RIGHT", "PRINTSCREEN")
}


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
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)


def list_visible_windows() -> list[tuple[int, str]]:
    """List visible titled windows, excluding NEX DIVE itself."""
    if platform.system() != "Windows":
        raise OSError("Window selection is currently supported on Windows only.")
    import ctypes, os
    user32 = ctypes.windll.user32
    current_pid = os.getpid()
    found = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def collect(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == current_pid:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title, length + 1)
        if title.value.strip():
            found.append((int(hwnd), title.value.strip()))
        return True

    callback = enum_proc(collect)
    user32.EnumWindows(callback, 0)
    return found


def press_key(key: str, *, enabled: bool, target_hwnd: int | None = None) -> None:
    """Send one explicitly approved key/chord to the selected visible target."""
    if not enabled:
        raise PermissionError("Enable screen control in the visible NEX DIVE window first.")
    if platform.system() != "Windows":
        raise OSError("Keyboard control is currently supported on Windows only.")
    if not target_hwnd:
        raise ValueError("Select a target window before sending a key.")
    normalized = validate_key(key)
    import ctypes, time
    user32 = ctypes.windll.user32
    hwnd = ctypes.c_void_p(target_hwnd)
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        raise ValueError("The selected target window is no longer available.")
    if not user32.SetForegroundWindow(hwnd):
        raise OSError("Windows did not allow focusing the selected target window.")
    time.sleep(0.12)

    vk, modifiers = key_virtual_code(normalized)
    key_up = 0x0002
    extended = 0x0001
    pressed = []
    try:
        for modifier in modifiers:
            user32.keybd_event(modifier, 0, 0, 0)
            pressed.append(modifier)
        flags = extended if vk in EXTENDED_KEYS else 0
        user32.keybd_event(vk, 0, flags, 0)
        user32.keybd_event(vk, 0, flags | key_up, 0)
    finally:
        for modifier in reversed(pressed):
            user32.keybd_event(modifier, 0, key_up, 0)




def move_mouse_relative(
    dx: int,
    dy: int,
    *,
    enabled: bool,
    target_hwnd: int | None = None,
) -> None:
    """Move the pointer/camera by a small relative delta without clicking."""
    if isinstance(dx, bool) or isinstance(dy, bool) or not isinstance(dx, int) or not isinstance(dy, int):
        raise ValueError("Mouse movement must use integer offsets.")
    if not (-180 <= dx <= 180 and -180 <= dy <= 180) or (dx == 0 and dy == 0):
        raise ValueError("Relative mouse movement must be between 1 and 180 pixels per axis.")
    if not enabled:
        raise PermissionError("Enable screen control before moving the view.")
    if platform.system() != "Windows":
        raise OSError("Relative mouse movement is currently supported on Windows only.")
    if not target_hwnd:
        raise ValueError("Select a target window before moving the view.")

    import ctypes
    user32 = ctypes.windll.user32
    hwnd = ctypes.c_void_p(target_hwnd)
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        raise ValueError("The selected target window is no longer available.")
    if not user32.SetForegroundWindow(hwnd):
        raise OSError("Windows did not allow focusing the selected target window.")
    user32.mouse_event(0x0001, dx, dy, 0, 0)



def press_navigation_key_for_duration(
    key: str,
    duration_ms: int,
    *,
    enabled: bool,
    target_hwnd: int | None = None,
) -> None:
    """Hold one non-combat navigation key briefly in the selected visible window.

    This is intended for a user-approved, bounded visual search session only.
    """
    normalized = validate_key(key)
    if normalized not in {"W", "A", "S", "D", "UP", "DOWN", "LEFT", "RIGHT"}:
        raise ValueError("Only basic navigation keys are allowed.")
    if isinstance(duration_ms, bool) or not isinstance(duration_ms, int) or not 120 <= duration_ms <= 700:
        raise ValueError("Navigation key duration must be between 120 and 700 ms.")
    if not enabled:
        raise PermissionError("Enable screen control before navigation.")
    if platform.system() != "Windows":
        raise OSError("Navigation control is currently supported on Windows only.")
    if not target_hwnd:
        raise ValueError("Select a target window before navigation.")

    import ctypes
    import time

    user32 = ctypes.windll.user32
    hwnd = ctypes.c_void_p(target_hwnd)
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        raise ValueError("The selected target window is no longer available.")
    if not user32.SetForegroundWindow(hwnd):
        raise OSError("Windows did not allow focusing the selected target window.")

    vk, modifiers = key_virtual_code(normalized)
    if modifiers:
        raise ValueError("Navigation actions cannot include modifier keys.")
    key_up = 0x0002
    extended = 0x0001 if vk in EXTENDED_KEYS else 0
    user32.keybd_event(vk, 0, extended, 0)
    try:
        time.sleep(duration_ms / 1000.0)
    finally:
        user32.keybd_event(vk, 0, extended | key_up, 0)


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
