"""Background monitoring loop: idle detection -> session capture -> finalize."""
from __future__ import annotations

import logging
import time

from .collectors.base import Sample
from .collectors.cpu_ram import CpuRamCollector
from .collectors.disk import DiskCollector
from .collectors.gpu_nvidia import GpuNvidiaCollector
from .collectors.presentmon import PresentMonCapture
from .config import Config
from .faults import scan_faults
from .session import GameDetector, GameInfo
from .storage import Store

log = logging.getLogger("gpm")


class SessionState:
    def __init__(self, info: GameInfo, started_at: float, pm_exe: str | None = None) -> None:
        self.info = info
        self.started_at = started_at
        self.last_seen = started_at
        self.pm_exe = pm_exe
        self.buffer: list[Sample] = []
        self.gpu: GpuNvidiaCollector | None = None
        self.cpu_ram: CpuRamCollector | None = None
        self.disk: DiskCollector | None = None
        self.presentmon: PresentMonCapture | None = None


def _finalize(store: Store, state: SessionState, session_id: int) -> dict:
    samples = state.buffer
    stats: dict = {"sample_count": len(samples)}
    if samples:
        def avg(key: str) -> float | None:
            vals = [getattr(s, key) for s in samples if getattr(s, key) is not None]
            return sum(vals) / len(vals) if vals else None

        def mx(key: str) -> float | None:
            vals = [getattr(s, key) for s in samples if getattr(s, key) is not None]
            return max(vals) if vals else None

        stats.update(
            avg_frametime_ms=avg("frametime_avg_ms"),
            jitter=avg("frametime_jitter"),
            cpu_avg=avg("cpu_total"),
            cpu_max_core_avg=avg("cpu_max_core"),
            gpu_avg=avg("gpu_util"),
            gpu_temp_max=mx("gpu_temp"),
            vram_used_max_mb=mx("vram_used_mb"),
            vram_total_mb=mx("vram_total_mb"),
            ram_max_pct=mx("ram_pct"),
            disk_write_max_mb_s=mx("disk_write_mb_s"),
        )
        fps_vals = [s.fps for s in samples if s.fps]
        if fps_vals:
            stats["avg_fps"] = sum(fps_vals) / len(fps_vals)
            stats["p1_low_fps"] = min(fps_vals)
        throttle_vals = [s.throttle_flags for s in samples if s.throttle_flags]
        if throttle_vals:
            heavy = 0x4 | 0x8 | 0x10 | 0x20
            throttled = sum(1 for s in samples if s.throttle_flags & heavy)
            span = (samples[-1].ts - samples[0].ts) or (len(samples) * 2.0)
            stats["throttle_seconds"] = throttled * span / max(1, len(samples))
    store.finalize_session(session_id, stats)
    return stats


def run_monitor(cfg: Config, store: Store, stop_check=None) -> None:  # noqa: C901
    """Run until stop_check() returns True. Designed for low idle footprint."""
    detector = GameDetector(cfg.games)
    mon = cfg.monitor
    state: SessionState | None = None
    session_id: int | None = None

    def end_session() -> None:
        nonlocal state, session_id
        assert state is not None and session_id is not None
        if state.presentmon:
            state.presentmon.stop()
        if state.gpu:
            state.gpu.close()
        end = time.time()
        _finalize(store, state, session_id)
        try:
            for fault in scan_faults(state.started_at, end):
                store.insert_fault(session_id, fault.ts, fault.kind,
                                   fault.source, fault.event_id, fault.message)
        except Exception:
            log.exception("fault scan failed")
        store.prune(mon.retention_days)
        log.info("session ended: %s", state.info.exe)
        state, session_id = None, None

    while not (stop_check and stop_check()):
        if state is None:
            info = detector.detect()
            if info is None:
                time.sleep(mon.idle_interval)
                continue
            pm_exe = None
            if cfg.presentmon.enabled:
                try:
                    from .presentmon_setup import ensure_presentmon
                    pm_exe = ensure_presentmon(cfg)
                except Exception:
                    log.exception("presentmon setup failed")
            session_id = store.start_session(info.exe, info.exe, info.pid, time.time())
            state = SessionState(info, time.time(), pm_exe)
            state.cpu_ram = CpuRamCollector()
            state.gpu = GpuNvidiaCollector()
            state.disk = DiskCollector()
            if cfg.presentmon.enabled:
                state.presentmon = PresentMonCapture(pm_exe or "", info.pid)
            log.info("session started: %s (pid %s, %s, frametimes: %s)",
                     info.exe, info.pid, info.reason, "on" if state.presentmon else "off")

        tick_start = time.time()
        s = Sample.now()
        if state.cpu_ram:
            try:
                state.cpu_ram.sample(s)
            except Exception:
                pass
        if state.gpu:
            try:
                state.gpu.sample(s)
            except Exception:
                pass
        if state.disk:
            try:
                state.disk.sample(s)
            except Exception:
                pass
        if state.presentmon:
            state.presentmon.poll()
            state.presentmon.fill(s)
        state.buffer.append(s)
        if len(state.buffer) >= mon.batch_size:
            store.insert_samples(session_id, state.buffer)
            state.buffer.clear()

        info = detector.detect()
        if info is not None:
            state.last_seen = time.time()
            if state.presentmon is not None and (
                    not state.presentmon.running or info.pid != state.info.pid):
                state.presentmon.stop()
                state.presentmon = PresentMonCapture(state.pm_exe or "", info.pid)
                state.info = info
        elif time.time() - state.last_seen > mon.grace_seconds:
            end_session()
            continue

        elapsed = time.time() - tick_start
        time.sleep(max(0.1, mon.sample_interval - elapsed))
