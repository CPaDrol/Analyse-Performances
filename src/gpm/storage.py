"""Compact SQLite storage (WAL mode) with retention pruning."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from .collectors.base import SAMPLE_COLUMNS, Sample

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game TEXT NOT NULL,
    exe TEXT NOT NULL,
    pid INTEGER,
    started_at REAL NOT NULL,
    ended_at REAL,
    avg_fps REAL,
    p1_low_fps REAL,
    avg_frametime_ms REAL,
    jitter REAL,
    cpu_avg REAL,
    cpu_max_core_avg REAL,
    gpu_avg REAL,
    gpu_temp_max REAL,
    vram_used_max_mb REAL,
    vram_total_mb REAL,
    ram_max_pct REAL,
    disk_write_max_mb_s REAL,
    sample_count INTEGER DEFAULT 0,
    throttle_seconds REAL DEFAULT 0,
    meta TEXT
);
CREATE TABLE IF NOT EXISTS samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    ts REAL NOT NULL,
    cpu_total REAL, cpu_max_core REAL, cpu_freq_mhz REAL,
    ram_pct REAL, ram_used_gb REAL, swap_pct REAL,
    gpu_util REAL, gpu_mem_util REAL, vram_used_mb REAL, vram_total_mb REAL,
    gpu_temp REAL, gpu_power REAL, gpu_clock_mhz REAL, fan_pct REAL,
    throttle_flags INTEGER,
    disk_read_mb_s REAL, disk_write_mb_s REAL,
    fps REAL, frametime_p1_ms REAL, frametime_avg_ms REAL, frametime_jitter REAL
);
CREATE INDEX IF NOT EXISTS idx_samples_session ON samples(session_id, ts);
CREATE TABLE IF NOT EXISTS faults (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER REFERENCES sessions(id) ON DELETE SET NULL,
    ts REAL NOT NULL,
    kind TEXT NOT NULL,
    source TEXT,
    event_id INTEGER,
    message TEXT
);
CREATE INDEX IF NOT EXISTS idx_faults_session ON faults(session_id, ts);
"""


class Store:
    def __init__(self, db_path: Path) -> None:
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- sessions ---------------------------------------------------------

    def start_session(self, game: str, exe: str, pid: int, started_at: float) -> int:
        cur = self._conn.execute(
            "INSERT INTO sessions (game, exe, pid, started_at) VALUES (?, ?, ?, ?)",
            (game, exe, pid, started_at),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def finalize_session(self, session_id: int, stats: dict, ended_at: float | None = None) -> None:
        stats = dict(stats)
        meta = stats.pop("meta", None)
        sets = ", ".join(f"{k} = ?" for k in stats)
        self._conn.execute(
            f"UPDATE sessions SET {sets}, ended_at = ?, meta = ? WHERE id = ?",
            list(stats.values()) + [ended_at or time.time(),
                                    json.dumps(meta) if meta else None, session_id],
        )
        self._conn.commit()

    def list_sessions(self, limit: int | None = None,
                      include_open: bool = False) -> list[sqlite3.Row]:
        sql = "SELECT * FROM sessions"
        if not include_open:
            sql += " WHERE ended_at IS NOT NULL"
        sql += " ORDER BY started_at DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return list(self._conn.execute(sql))

    def get_session(self, session_id: int) -> sqlite3.Row | None:
        row = self._conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return row

    # -- samples ----------------------------------------------------------

    def insert_samples(self, session_id: int, samples: list[Sample]) -> None:
        if not samples:
            return
        cols = ", ".join(SAMPLE_COLUMNS)
        marks = ", ".join("?" for _ in SAMPLE_COLUMNS)
        self._conn.executemany(
            f"INSERT INTO samples ({cols}) VALUES ({marks})",
            [s.to_row(session_id) for s in samples],
        )
        self._conn.commit()

    def session_samples(self, session_id: int) -> list[sqlite3.Row]:
        return list(self._conn.execute(
            "SELECT * FROM samples WHERE session_id = ? ORDER BY ts", (session_id,)
        ))

    # -- faults -----------------------------------------------------------

    def insert_fault(self, session_id: int | None, ts: float,
                     kind: str, source: str | None, event_id: int | None,
                     message: str | None) -> None:
        self._conn.execute(
            "INSERT INTO faults (session_id, ts, kind, source, event_id, message)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, ts, kind, source, event_id, message),
        )
        self._conn.commit()

    def session_faults(self, session_id: int) -> list[sqlite3.Row]:
        return list(self._conn.execute(
            "SELECT * FROM faults WHERE session_id = ? ORDER BY ts", (session_id,)
        ))

    # -- retention --------------------------------------------------------

    def prune(self, retention_days: int) -> int:
        cutoff = time.time() - retention_days * 86400
        cur = self._conn.execute("DELETE FROM sessions WHERE started_at < ?", (cutoff,))
        self._conn.execute("DELETE FROM faults WHERE session_id IS NULL AND ts < ?", (cutoff,))
        self._conn.commit()
        return cur.rowcount
