"""Locate or download Intel PresentMon for frametime (FPS, 1% low) capture.

PresentMon 1.7.1 is a standalone signed exe from Intel's GameTechDev GitHub;
it uses ETW and works for every GPU vendor without injecting code into games.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path
from urllib.error import URLError

PM_VERSION = "1.7.1"
PM_URL = (f"https://github.com/GameTechDev/PresentMon/releases/download/"
          f"v{PM_VERSION}/PresentMon-{PM_VERSION}-x64.exe")


def exe_name() -> str:
    return f"PresentMon-{PM_VERSION}-x64.exe"


def find_presentmon(cfg) -> str | None:
    """Existing install: explicit config path first, then PATH."""
    candidates: list[Path] = []
    if cfg.presentmon.exe:
        candidates.append(Path(cfg.presentmon.exe))
    which = shutil.which("PresentMon") or shutil.which("presentmon")
    if which:
        candidates.append(Path(which))
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def download_presentmon(dest_dir: Path, timeout: int = 180) -> Path | None:
    """Download the standalone exe into dest_dir. Windows only."""
    if sys.platform != "win32":
        return None
    try:
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / exe_name()
        if dest.is_file() and dest.stat().st_size > 100_000:
            return dest
        with urllib_urlopen(PM_URL, timeout=timeout) as resp, open(dest, "wb") as f:
            while chunk := resp.read(256 * 1024):
                f.write(chunk)
        return dest if dest.is_file() and dest.stat().st_size > 100_000 else None
    except (URLError, OSError):
        return None


def urllib_urlopen(url: str, timeout: int):
    from urllib.request import urlopen
    return urlopen(url, timeout=timeout)


def ensure_presentmon(cfg) -> str | None:
    """Find or (if allowed and on Windows) download PresentMon."""
    found = find_presentmon(cfg)
    if found:
        return found
    if not cfg.presentmon.auto_download:
        return None
    data_dir = cfg.resolved_data_dir
    downloaded = download_presentmon(data_dir / "PresentMon")
    return str(downloaded) if downloaded else None
