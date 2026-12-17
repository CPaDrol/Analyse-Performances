"""Cross-session aggregation: per-game advice, recurring issues, FPS trends."""
from __future__ import annotations

from dataclasses import dataclass, field

from .rules import SessionStats, analyze

_SEV_WEIGHT = {"critical": 3, "warning": 2, "info": 1}


def collect_session_stats(store) -> list[SessionStats]:
    """All finalized sessions, oldest first, with their faults attached."""
    out = []
    for row in reversed(store.list_sessions()):
        faults = [dict(f) for f in store.session_faults(row["id"])]
        out.append(SessionStats.from_row(row, faults))
    return out


@dataclass
class GameAdvice:
    game: str
    session_count: int = 0
    total_playtime_s: float = 0.0
    avg_fps: float | None = None
    avg_p1_low: float | None = None
    avg_cpu: float | None = None
    avg_gpu: float | None = None
    fps_trend_pct: float | None = None
    finding_counts: dict[str, int] = field(default_factory=dict)
    finding_severity: dict[str, str] = field(default_factory=dict)
    recommendation_counts: dict[str, int] = field(default_factory=dict)

    def priority_findings(self) -> list[tuple[str, str, int]]:
        """(severity, title, count) sorted by impact (severity x frequency)."""
        items = [(self.finding_severity[t], t, c) for t, c in self.finding_counts.items()]
        return sorted(items, key=lambda it: (_SEV_WEIGHT[it[0]] * it[2], it[2]), reverse=True)

    def top_recommendation_ids(self, limit: int = 6) -> list[str]:
        return [rid for rid, _ in
                sorted(self.recommendation_counts.items(), key=lambda kv: -kv[1])][:limit]


def aggregate_game(game: str, stats_list: list[SessionStats]) -> GameAdvice:
    """Aggregate every finalized session of one game, oldest first."""
    adv = GameAdvice(game=game)
    sessions = [s for s in stats_list if s.game.lower() == game.lower()]
    adv.session_count = len(sessions)
    if not sessions:
        return adv
    adv.total_playtime_s = sum(max(0.0, s.duration_s) for s in sessions)

    def avg(values: list[float | None]) -> float | None:
        vals = [v for v in values if v is not None]
        return sum(vals) / len(vals) if vals else None

    adv.avg_fps = avg([s.avg_fps for s in sessions])
    adv.avg_p1_low = avg([s.p1_low_fps for s in sessions])
    adv.avg_cpu = avg([s.cpu_avg for s in sessions])
    adv.avg_gpu = avg([s.gpu_avg for s in sessions])

    fps = [s.avg_fps for s in sessions if s.avg_fps]
    if len(fps) >= 2:
        half = len(fps) // 2
        old = sum(fps[:half]) / half
        new = sum(fps[half:]) / (len(fps) - half)
        if old > 0:
            adv.fps_trend_pct = (new - old) / old * 100

    for s in sessions:
        for f in analyze(s):
            if f.severity == "info":
                continue
            adv.finding_counts[f.title] = adv.finding_counts.get(f.title, 0) + 1
            cur = adv.finding_severity.get(f.title)
            if cur is None or _SEV_WEIGHT[f.severity] > _SEV_WEIGHT[cur]:
                adv.finding_severity[f.title] = f.severity
            for rid in f.recommendation_ids:
                adv.recommendation_counts[rid] = adv.recommendation_counts.get(rid, 0) + 1
    return adv
