"""Minimal Win32 wrappers via ctypes. All functions return None off-Windows."""
from __future__ import annotations

import ctypes
import sys

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:  # pragma: no cover - exercised only on Windows
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def get_foreground_window() -> int | None:
    if not IS_WINDOWS:  # pragma: no cover
        return None
    return user32.GetForegroundWindow() or None  # type: ignore[union-attr]


def get_window_pid(hwnd: int) -> int | None:
    if not IS_WINDOWS:  # pragma: no cover
        return None
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value or None


def get_window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) or None."""
    if not IS_WINDOWS:  # pragma: no cover
        return None

    class RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    rect = RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return (rect.left, rect.top, rect.right, rect.bottom)


def get_primary_monitor_rect() -> tuple[int, int, int, int] | None:
    if not IS_WINDOWS:  # pragma: no cover
        return None

    class RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    rect = RECT()
    if not user32.GetClientRect(user32.GetDesktopWindow(), ctypes.byref(rect)):
        return None
    return (rect.left, rect.top, rect.right, rect.bottom)


def is_fullscreen(hwnd: int, tolerance: int = 4) -> bool:
    """True when the window covers its monitor (borderless or exclusive)."""
    if not IS_WINDOWS:  # pragma: no cover
        return False
    win = get_window_rect(hwnd)
    mon = get_primary_monitor_rect()
    if not win or not mon:
        return False
    return all(abs(w - m) <= tolerance for w, m in zip(win, mon))


def get_process_name(pid: int) -> str | None:
    """Executable name (e.g. 'game.exe') for a pid, via QueryFullProcessImageName."""
    if not IS_WINDOWS or not pid:  # pragma: no cover
        return None
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)  # type: ignore[union-attr]
    if not h:
        return None
    try:
        size = ctypes.c_ulong(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        if not kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):  # type: ignore[union-attr]
            return None
        return buf.value.rsplit("\\", 1)[-1]
    finally:
        kernel32.CloseHandle(h)  # type: ignore[union-attr]
