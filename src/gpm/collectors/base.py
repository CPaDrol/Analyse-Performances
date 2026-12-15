"""Shared sample structure for all collectors."""
from __future__ import annotations

import time
from dataclasses import dataclass, asdict


@dataclass
class Sample:
    ts: float = 0.0
    cpu_total: float | None = None        # %
    cpu_max_core: float | None = None     # % busiest core
    cpu_freq_mhz: float | None = None
    ram_pct: float | None = None
    ram_used_gb: float | None = None
    swap_pct: float | None = None
    gpu_util: float | None = None         # %
    gpu_mem_util: float | None = None     # %
    vram_used_mb: float | None = None
    vram_total_mb: float | None = None
    gpu_temp: float | None = None         # C
    gpu_power: float | None = None        # W
    gpu_clock_mhz: float | None = None
    fan_pct: float | None = None
    throttle_flags: int = 0               # NVML bitmask, 0 = unknown/none
    disk_read_mb_s: float | None = None
    disk_write_mb_s: float | None = None
    fps: float | None = None              # PresentMon, if available
    frametime_p1_ms: float | None = None  # 1% low frametime over the window
    frametime_avg_ms: float | None = None
    frametime_jitter: float | None = None # std/mean of frametimes

    def to_row(self, session_id: int) -> tuple:
        d = asdict(self)
        d["session_id"] = session_id
        if not d["ts"]:
            d["ts"] = time.time()
        return tuple(d[k] for k in SAMPLE_COLUMNS)

    @staticmethod
    def now() -> "Sample":
        return Sample(ts=time.time())


SAMPLE_COLUMNS = [
    "session_id", "ts", "cpu_total", "cpu_max_core", "cpu_freq_mhz",
    "ram_pct", "ram_used_gb", "swap_pct",
    "gpu_util", "gpu_mem_util", "vram_used_mb", "vram_total_mb",
    "gpu_temp", "gpu_power", "gpu_clock_mhz", "fan_pct", "throttle_flags",
    "disk_read_mb_s", "disk_write_mb_s",
    "fps", "frametime_p1_ms", "frametime_avg_ms", "frametime_jitter",
]
