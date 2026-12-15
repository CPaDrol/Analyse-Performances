"""Game session detection: foreground fullscreen process or known game list."""
from __future__ import annotations

from dataclasses import dataclass

from . import winapi

SYSTEM_PROCESSES = {
    "explorer.exe", "dwm.exe", "winlogon.exe", "csrss.exe", "svchost.exe",
    "searchhost.exe", "shellexperiencehost.exe", "textinputhost.exe",
    "applicationframehost.exe", "runtimebroker.exe", "widgets.exe",
    "msedgewebview2.exe", "msedge.exe", "chrome.exe", "firefox.exe",
    "taskmgr.exe", "cmd.exe", "powershell.exe", "windowsterminal.exe",
    "steam.exe", "epicgameslauncher.exe", "battle.net.exe", "gog galaxy.exe",
    "ubisoft connect.exe", "eaapp.exe", "origin.exe", "discord.exe",
    "spotify.exe", "opera.exe", "brave.exe", "code.exe", "devenv.exe",
}


@dataclass(frozen=True)
class GameInfo:
    exe: str          # lowercase, with .exe
    pid: int
    reason: str       # "known" or "fullscreen"


class GameDetector:
    """Stateless detector; call `detect()` on every idle tick."""

    def __init__(self, known_games: list[str] | None = None) -> None:
        self.known = {g.lower().removesuffix(".exe") for g in (known_games or [])}

    def detect(self) -> GameInfo | None:
        """Return the currently running game, or None.

        A game is either a listed executable or a fullscreen foreground
        process that is not a known system/launcher app.
        """
        hwnd = winapi.get_foreground_window()
        if hwnd is None:
            return None
        pid = winapi.get_window_pid(hwnd)
        if pid is None:
            return None
        name = winapi.get_process_name(pid)
        if not name:
            return None
        exe = name.lower()
        if exe.removesuffix(".exe") in self.known:
            return GameInfo(exe=exe, pid=pid, reason="known")
        if exe in SYSTEM_PROCESSES:
            return None
        if winapi.is_fullscreen(hwnd):
            return GameInfo(exe=exe, pid=pid, reason="fullscreen")
        return None
