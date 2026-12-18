"""Configuration loading (TOML) with light defaults."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_TOML = """\
# gpm configuration. Copy to the path printed by `gpm status` and edit.
[monitor]
# Seconds between full samples while a game is running.
sample_interval = 2.0
# Seconds between foreground checks while idle.
idle_interval = 5.0
# Keep the monitor sampling this long after a game stops being foreground.
grace_seconds = 30.0
# Flush collected samples to SQLite every N samples.
batch_size = 30
# Delete sessions older than this many days at session end.
retention_days = 90

[paths]
# Where the SQLite database lives. Empty = default (%%APPDATA%%/gpm on Windows).
data_dir = ""

[games]
# Executables (lowercase, without .exe) always treated as games even without
# fullscreen detection. Executable names only, no paths.
known = [
    # "cyberpunk2077",
]

[presentmon]
# Enable frametime capture (FPS, 1% low) through Intel PresentMon.
enabled = true
# Explicit path to PresentMon.exe if you already have it.
exe = ""
# If absent, download the official standalone exe (Intel GameTechDev GitHub)
# into the gpm data directory at the first session.
auto_download = true

[analysis]
# Enable optional LLM synthesis through the Mistral API.
llm_enabled = false
# Model used when llm_enabled.
llm_model = "mistral-small-latest"
# API key: set env var MISTRAL_API_KEY (recommended) or put it here.
# api_key = ""

[report]
output_dir = ""
"""


@dataclass
class MonitorConfig:
    sample_interval: float = 2.0
    idle_interval: float = 5.0
    grace_seconds: float = 30.0
    batch_size: int = 30
    retention_days: int = 90


@dataclass
class PresentMonConfig:
    enabled: bool = True
    exe: str = ""
    auto_download: bool = True


@dataclass
class AnalysisConfig:
    llm_enabled: bool = False
    llm_model: str = "mistral-small-latest"
    api_key: str = ""


@dataclass
class ReportConfig:
    output_dir: str = ""


@dataclass
class Config:
    monitor: MonitorConfig = field(default_factory=MonitorConfig)
    presentmon: PresentMonConfig = field(default_factory=PresentMonConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    report: ReportConfig = field(default_factory=ReportConfig)
    games: list[str] = field(default_factory=list)
    data_dir: Path | None = None
    config_path: Path | None = None

    @property
    def resolved_data_dir(self) -> Path:
        if self.data_dir:
            return Path(self.data_dir)
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "gpm"
        return Path.home() / ".gpm"


def default_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home()
    return base / "gpm" / "config.toml"


def load_config(path: Path | None = None) -> Config:
    cfg = Config()
    path = path or default_config_path()
    cfg.config_path = path
    if not path.is_file():
        return cfg
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    mon = raw.get("monitor", {})
    cfg.monitor = MonitorConfig(
        sample_interval=float(mon.get("sample_interval", cfg.monitor.sample_interval)),
        idle_interval=float(mon.get("idle_interval", cfg.monitor.idle_interval)),
        grace_seconds=float(mon.get("grace_seconds", cfg.monitor.grace_seconds)),
        batch_size=int(mon.get("batch_size", cfg.monitor.batch_size)),
        retention_days=int(mon.get("retention_days", cfg.monitor.retention_days)),
    )
    pm = raw.get("presentmon", {})
    cfg.presentmon = PresentMonConfig(
        enabled=bool(pm.get("enabled", cfg.presentmon.enabled)),
        exe=str(pm.get("exe", "")),
        auto_download=bool(pm.get("auto_download", cfg.presentmon.auto_download)),
    )
    an = raw.get("analysis", {})
    cfg.analysis = AnalysisConfig(
        llm_enabled=bool(an.get("llm_enabled", cfg.analysis.llm_enabled)),
        llm_model=str(an.get("llm_model", cfg.analysis.llm_model)),
        api_key=str(an.get("api_key", "")) or os.environ.get("MISTRAL_API_KEY", ""),
    )
    rep = raw.get("report", {})
    cfg.report = ReportConfig(output_dir=str(rep.get("output_dir", "")))
    cfg.games = [g.lower().removesuffix(".exe") for g in raw.get("games", {}).get("known", [])]
    data_dir = str(raw.get("paths", {}).get("data_dir", ""))
    cfg.data_dir = Path(data_dir) if data_dir else None
    return cfg


def write_default_config(path: Path | None = None) -> Path:
    path = path or default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_CONFIG_TOML, encoding="utf-8")
    return path
