"""Rule-based analysis of a session. Pure functions, fully testable."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Finding:
    severity: str          # "info" | "warning" | "critical"
    title: str
    detail: str
    recommendation_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "severity": self.severity, "title": self.title,
            "detail": self.detail, "recommendation_ids": self.recommendation_ids,
        }


@dataclass
class SessionStats:
    game: str
    duration_s: float = 0.0
    avg_fps: float | None = None
    p1_low_fps: float | None = None
    avg_frametime_ms: float | None = None
    jitter: float | None = None
    cpu_avg: float | None = None
    cpu_max_core_avg: float | None = None
    gpu_avg: float | None = None
    gpu_temp_max: float | None = None
    vram_used_max_mb: float | None = None
    vram_total_mb: float | None = None
    ram_max_pct: float | None = None
    disk_write_max_mb_s: float | None = None
    throttle_seconds: float = 0.0
    faults: list[dict] = field(default_factory=list)

    @classmethod
    def from_row(cls, row, faults: list[dict] | None = None) -> "SessionStats":
        return cls(
            game=row["game"],
            duration_s=(row["ended_at"] or 0) - (row["started_at"] or 0),
            avg_fps=row["avg_fps"], p1_low_fps=row["p1_low_fps"],
            avg_frametime_ms=row["avg_frametime_ms"], jitter=row["jitter"],
            cpu_avg=row["cpu_avg"], cpu_max_core_avg=row["cpu_max_core_avg"],
            gpu_avg=row["gpu_avg"], gpu_temp_max=row["gpu_temp_max"],
            vram_used_max_mb=row["vram_used_max_mb"], vram_total_mb=row["vram_total_mb"],
            ram_max_pct=row["ram_max_pct"], disk_write_max_mb_s=row["disk_write_max_mb_s"],
            throttle_seconds=row["throttle_seconds"] or 0.0,
            faults=faults or [],
        )


def _load_level(fps: float | None) -> str:
    if fps is None:
        return "inconnu"
    if fps >= 100:
        return "excellent"
    if fps >= 60:
        return "bon"
    if fps >= 45:
        return "moyen"
    return "faible"


def analyze(stats: SessionStats) -> list[Finding]:
    findings: list[Finding] = []

    if stats.gpu_avg is not None and stats.cpu_avg is not None:
        if stats.gpu_avg >= 90 and stats.cpu_avg <= 75:
            findings.append(Finding(
                "info", "Session limitée par le GPU (GPU-bound)",
                f"GPU à {stats.gpu_avg:.0f}% en moyenne, CPU à {stats.cpu_avg:.0f}%. "
                "C'est le comportement attendu et sain : la carte graphique travaille "
                "à plein régime et délivre le maximum.", [],
            ))
        elif stats.cpu_avg >= 85 and stats.gpu_avg is not None and stats.gpu_avg < 80:
            findings.append(Finding(
                "warning", "Goulot d'étranglement CPU",
                f"CPU saturé ({stats.cpu_avg:.0f}% moyen, cœur le plus chargé "
                f"{stats.cpu_max_core_avg or 0:.0f}%) alors que le GPU n'est qu'à "
                f"{stats.gpu_avg:.0f}%. Le processeur limite les FPS.",
                ["cpu_background", "cpu_affinity", "settings_draw_distance"],
            ))

    if (stats.vram_used_max_mb is not None and stats.vram_total_mb
            and stats.vram_used_max_mb >= 0.95 * stats.vram_total_mb):
        findings.append(Finding(
            "warning", "VRAM saturée",
            f"{stats.vram_used_max_mb / 1024:.1f} Go de VRAM utilisés sur "
            f"{stats.vram_total_mb / 1024:.1f} Go. Au-delà, les textures débordent "
            "en RAM système et provoquent des chutes de FPS et des micro-freezes.",
            ["settings_vram", "settings_texture", "nvidia_profile"],
        ))

    if stats.gpu_temp_max is not None and stats.gpu_temp_max >= 83:
        findings.append(Finding(
            "warning" if stats.gpu_temp_max < 88 else "critical",
            "Température GPU élevée",
            f"Température GPU maximale de {stats.gpu_temp_max:.0f}°C. "
            "Au-delà de ~83-85°C, la carte réduit ses horloges (thermal throttling) "
            "et perd des performances.",
            ["dust_clean", "fan_curve", "case_airflow", "settings_cap_fps"],
        ))

    if stats.throttle_seconds >= 30:
        findings.append(Finding(
            "warning", "Throttling détecté",
            f"Le GPU a réduit sa puissance environ {stats.throttle_seconds:.0f}s "
            "pendant la session (limite thermique ou de puissance).",
            ["settings_cap_fps", "power_limit", "case_airflow"],
        ))

    if (stats.p1_low_fps is not None and stats.avg_fps
            and stats.avg_fps > 0 and stats.p1_low_fps < 0.55 * stats.avg_fps):
        findings.append(Finding(
            "warning", "Chutes de FPS importantes (stutter)",
            f"FPS moyen {stats.avg_fps:.0f} mais 1% low à {stats.p1_low_fps:.0f} : "
            "des micro-freezes marquent la session malgré une moyenne correcte.",
            ["settings_shaders", "xmp_ram", "nvidia_reflex", "hags_toggle"],
        ))
    elif stats.avg_fps is not None:
        findings.append(Finding(
            "info", f"Fluidité {_load_level(stats.avg_fps)}",
            f"FPS moyen {stats.avg_fps:.0f}"
            + (f", 1% low à {stats.p1_low_fps:.0f}" if stats.p1_low_fps else "")
            + ".", [],
        ))

    if stats.jitter is not None and stats.jitter > 0.35:
        findings.append(Finding(
            "warning", "Frametimes irréguliers",
            f"Variation des frametimes de {stats.jitter * 100:.0f}% autour de la "
            "moyenne : rendu instable même si la moyenne de FPS semble correcte.",
            ["settings_cap_fps", "nvidia_reflex", "hags_toggle"],
        ))

    if stats.ram_max_pct is not None and stats.ram_max_pct >= 92:
        findings.append(Finding(
            "warning", "RAM système sous pression",
            f"{stats.ram_max_pct:.0f}% de RAM utilisée en pointe. Le système pagine, "
            "ce qui provoque des micro-freezes.",
            ["xmp_ram", "close_background", "more_ram"],
        ))

    if stats.disk_write_max_mb_s is not None and stats.disk_write_max_mb_s > 150:
        findings.append(Finding(
            "info", "Écritures disque importantes en jeu",
            f"Jusqu'à {stats.disk_write_max_mb_s:.0f} Mo/s écrits pendant la session "
            "(shaders, captures, enregistrements). Sur un disque HDD, cela cause des "
            "saccades.",
            ["game_on_ssd", "shader_cache_ssd"],
        ))

    crashes = [f for f in stats.faults if f.get("kind") == "crash"]
    wheas = [f for f in stats.faults if f.get("kind") == "whea"]
    resets = [f for f in stats.faults if f.get("kind") == "gpu_driver_reset"]
    if crashes:
        findings.append(Finding(
            "critical", "Crash/hang détecté pendant la session",
            f"{len(crashes)} crash(s) ou blocage(s) enregistré(s) : "
            + "; ".join(f.get("message", "")[:120] for f in crashes[:2]),
            ["update_gpu_driver", "verify_game_files", "check_overlays"],
        ))
    if resets:
        findings.append(Finding(
            "critical", "Pilote GPU réinitialisé",
            "Le pilote graphique a cessé de répondre puis a été réinitialisé "
            "(TDR). Symptôme typique d'un driver instable, d'un OC instable ou "
            "d'une alimentation limite.",
            ["ddu_clean_install", "check_overclock", "check_psu"],
        ))
    if wheas:
        findings.append(Finding(
            "critical", "Erreur matérielle (WHEA)",
            f"{len(wheas)} erreur(s) matérielle(s) signalée(s) par Windows : "
            + "; ".join(f.get("message", "")[:120] for f in wheas[:2]),
            ["check_overclock", "stress_test", "update_bios"],
        ))

    return findings
