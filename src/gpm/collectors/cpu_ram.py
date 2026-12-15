"""CPU / RAM collector (psutil, best effort)."""
from __future__ import annotations

from ..collectors.base import Sample


class CpuRamCollector:
    def __init__(self) -> None:
        import psutil  # local import: keeps module import cheap
        self._psutil = psutil
        self._prev_disk = None
        self._prev_time = None

    def sample(self, s: Sample) -> None:
        ps = self._psutil
        s.cpu_total = ps.cpu_percent(interval=None)
        per_core = ps.cpu_percent(interval=None, percpu=True)
        if per_core:
            s.cpu_max_core = max(per_core)
        freq = ps.cpu_freq()
        if freq:
            s.cpu_freq_mhz = freq.current
        vm = ps.virtual_memory()
        s.ram_pct = vm.percent
        s.ram_used_gb = (vm.total - vm.available) / (1024 ** 3)
        sm = ps.swap_memory()
        s.swap_pct = sm.percent
