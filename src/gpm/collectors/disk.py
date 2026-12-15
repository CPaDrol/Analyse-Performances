"""Disk I/O collector (system-wide, psutil)."""
from __future__ import annotations

import time

from ..collectors.base import Sample


class DiskCollector:
    def __init__(self) -> None:
        import psutil
        self._psutil = psutil
        self._prev = psutil.disk_io_counters()
        self._prev_ts = time.monotonic()

    def sample(self, s: Sample) -> None:
        cur = self._psutil.disk_io_counters()
        now = time.monotonic()
        if cur and self._prev and now > self._prev_ts:
            dt = now - self._prev_ts
            s.disk_read_mb_s = (cur.read_bytes - self._prev.read_bytes) / dt / (1024 ** 2)
            s.disk_write_mb_s = (cur.write_bytes - self._prev.write_bytes) / dt / (1024 ** 2)
        self._prev, self._prev_ts = cur, now
