"""Optional frametime capture through Intel PresentMon (external CLI).

PresentMon uses ETW and works for all GPU vendors without injecting code.
Download the standalone exe and point [presentmon].exe at it, or put it on
PATH. When absent, FPS/frametime columns simply stay empty.
"""
from __future__ import annotations

import csv
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


class PresentMonCapture:
    """Wraps one PresentMon process; polls its CSV for rolling frametimes."""

    def __init__(self, exe: str, target_pid: int, window_seconds: float = 20.0) -> None:
        self.window_seconds = window_seconds
        self._proc: subprocess.Popen | None = None
        self._csv_path: Path | None = None
        self._offset = 0
        self._rows: list[float] = []  # recent frametimes (ms)
        exe_path = exe or shutil.which("PresentMon") or shutil.which("presentmon") or ""
        if not exe_path:
            return
        self._csv_path = Path(tempfile.gettempdir()) / f"presentmon_{target_pid}_{int(time.time())}.csv"
        try:
            self._proc = subprocess.Popen(
                [exe_path, "-process_id", str(target_pid),
                 "-output_csv", str(self._csv_path), "-no_top_stats"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError:
            self._proc = None

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def poll(self) -> None:
        """Read new CSV lines and keep the rolling frametime window."""
        if not self.running or not self._csv_path:
            return
        try:
            with open(self._csv_path, newline="", encoding="utf-8", errors="replace") as f:
                f.seek(self._offset)
                reader = csv.DictReader(f)
                for row in reader:
                    ft = self._extract_frametime(row)
                    if ft and 0 < ft < 10_000:
                        self._rows.append(ft)
                self._offset = f.tell()
        except (OSError, ValueError):
            pass
        cutoff = self.window_seconds * 1000.0
        total = 0.0
        while self._rows and total > cutoff:
            total -= self._rows.pop(0)

    @staticmethod
    def _extract_frametime(row: dict) -> float | None:
        for key in ("msBetweenPresents", "MsBetweenPresents",
                    "msBetweenDisplayChange", "MsBetweenDisplayChange"):
            v = row.get(key)
            if v not in (None, "", "NA"):
                try:
                    return float(v)
                except ValueError:
                    continue
        return None

    def fill(self, s) -> None:
        """Fill fps / frametime stats into a Sample."""
        if not self._rows:
            return
        rows = self._rows
        avg = sum(rows) / len(rows)
        s.frametime_avg_ms = avg
        s.fps = 1000.0 / avg if avg > 0 else None
        if len(rows) >= 20:
            p1_index = max(0, int(len(rows) * 0.99) - 1)
            s.frametime_p1_ms = sorted(rows)[p1_index]
            mean = avg
            var = sum((r - mean) ** 2 for r in rows) / len(rows)
            s.frametime_jitter = (var ** 0.5) / mean if mean > 0 else 0.0

    def stop(self) -> None:
        if self._proc:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=5)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None
        if self._csv_path:
            try:
                os.unlink(self._csv_path)
            except OSError:
                pass
