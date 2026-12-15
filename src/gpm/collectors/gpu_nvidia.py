"""NVIDIA GPU collector via NVML (nvidia-ml-py). Degrades silently if absent."""
from __future__ import annotations

from ..collectors.base import Sample

THROTTLE_BITMASK_NAMES = {
    0x1: "gpu_idle",
    0x2: "gpu_app_clocks",
    0x4: "sw_power_cap",
    0x8: "hw_slowdown_thermal",
    0x10: "hw_slowdown_power_brake",
    0x20: "sw_thermal_slowdown",
    0x40: "sync_boost",
    0x80: "sw_power_cap_accel",
    0x100: "hw_thermal_slowdown_accel",
}


class GpuNvidiaCollector:
    def __init__(self) -> None:
        self._nvml = None
        self._handle = None
        self.available = False
        self.name = ""
        try:
            import pynvml
            pynvml.nvmlInit()
            self._nvml = pynvml
            self._handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            self.name = pynvml.nvmlDeviceGetName(self._handle)
            if isinstance(self.name, bytes):
                self.name = self.name.decode("utf-8", "replace")
            self.available = True
        except Exception:
            self.available = False

    def close(self) -> None:
        if self._nvml and self.available:
            try:
                self._nvml.nvmlShutdown()
            except Exception:
                pass

    def sample(self, s: Sample) -> None:
        if not self.available:
            return
        nv, h = self._nvml, self._handle
        util = nv.nvmlDeviceGetUtilizationRates(h)
        s.gpu_util = float(util.gpu)
        s.gpu_mem_util = float(util.memory)
        mem = nv.nvmlDeviceGetMemoryInfo(h)
        s.vram_used_mb = mem.used / (1024 ** 2)
        s.vram_total_mb = mem.total / (1024 ** 2)
        try:
            s.gpu_temp = float(nv.nvmlDeviceGetTemperature(h, nv.NVML_TEMPERATURE_GPU))
        except Exception:
            pass
        try:
            s.gpu_power = nv.nvmlDeviceGetPowerUsage(h) / 1000.0
        except Exception:
            pass
        try:
            s.gpu_clock_mhz = float(nv.nvmlDeviceGetClockInfo(h, nv.NVML_CLOCK_SM))
        except Exception:
            pass
        try:
            s.fan_pct = float(nv.nvmlDeviceGetFanSpeed(h))
        except Exception:
            pass
        try:
            s.throttle_flags = int(nv.nvmlDeviceGetCurrentClocksThrottleReasons(h))
        except Exception:
            pass

    def throttle_names(self, flags: int) -> list[str]:
        return [n for bit, n in THROTTLE_BITMASK_NAMES.items() if flags & bit
                and bit in (0x4, 0x8, 0x10, 0x20)]
