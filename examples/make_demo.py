"""Génère des données de démonstration réalistes et des rapports d'exemple.

Utilisation (après `pip install -e .`) :
    python examples/make_demo.py

Produit :
    examples/demo_appdata/gpm/           base SQLite de démo
    examples/demo_*.md                   rapports générés par le vrai pipeline
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

from gpm.collectors.base import Sample  # noqa: E402
from gpm.storage import Store  # noqa: E402

NOW = time.time()
DEMO_APPDATA = HERE / "demo_appdata"

SESSIONS = [
    {
        "game": "elden_ring", "exe": "eldenring.exe", "pid": 4212,
        "started": NOW - 6 * 86400, "duration": 5400,
        "stats": dict(avg_fps=58, p1_low_fps=50, cpu_avg=62, cpu_max_core_avg=88,
                      gpu_avg=88, gpu_temp_max=74, vram_used_max_mb=5800,
                      vram_total_mb=8192, ram_max_pct=68, disk_write_max_mb_s=8,
                      avg_frametime_ms=17.2, jitter=0.12, sample_count=90,
                      throttle_seconds=0),
        "faults": [("crash", "Application Error", 1000,
                    "eldenring.exe a cessé de fonctionner ; module défaillant : dinput8.dll")],
        "sample_base": dict(cpu_total=62, cpu_max_core=88, gpu_util=88, gpu_temp=74,
                            vram_used_mb=5800, ram_pct=68, fps=58),
    },
    {
        "game": "starfield", "exe": "Starfield.exe", "pid": 8136,
        "started": NOW - 2 * 86400, "duration": 3600,
        "stats": dict(avg_fps=47, p1_low_fps=19, cpu_avg=93, cpu_max_core_avg=100,
                      gpu_avg=61, gpu_temp_max=86, vram_used_max_mb=7900,
                      vram_total_mb=8192, ram_max_pct=93, disk_write_max_mb_s=180,
                      avg_frametime_ms=21.3, jitter=0.42, sample_count=60,
                      throttle_seconds=95),
        "faults": [("whea", "Microsoft-Windows-WHEA-Logger", 19,
                    "Erreur matérielle corrigée ; composant : processeur ; cache hierarchy error")],
        "sample_base": dict(cpu_total=93, cpu_max_core=100, gpu_util=61, gpu_temp=86,
                            vram_used_mb=7900, ram_pct=93, fps=47),
    },
    {
        "game": "counter-strike 2", "exe": "cs2.exe", "pid": 9420,
        "started": NOW - 3600 * 5, "duration": 3000,
        "stats": dict(avg_fps=240, p1_low_fps=205, cpu_avg=48, cpu_max_core_avg=72,
                      gpu_avg=93, gpu_temp_max=71, vram_used_max_mb=4100,
                      vram_total_mb=8192, ram_max_pct=58, disk_write_max_mb_s=12,
                      avg_frametime_ms=4.2, jitter=0.06, sample_count=50,
                      throttle_seconds=0),
        "faults": [],
        "sample_base": dict(cpu_total=48, cpu_max_core=72, gpu_util=93, gpu_temp=71,
                            vram_used_mb=4100, ram_pct=58, fps=240),
    },
]


def main() -> None:
    db_path = DEMO_APPDATA / "gpm" / "sessions.db"
    if db_path.exists():
        db_path.unlink()
    store = Store(db_path)
    for s in SESSIONS:
        sid = store.start_session(s["game"], s["exe"], s["pid"], s["started"])
        base = s["sample_base"]
        n = max(10, int(s["duration"] / 60))
        samples = []
        for i in range(n):
            sample = Sample(ts=s["started"] + i * 60)
            for key, value in base.items():
                setattr(sample, key, float(value))
            sample.ram_used_gb = base["ram_pct"] * 0.32 / 10
            sample.vram_total_mb = 8192
            sample.gpu_power = 180 + i % 40
            sample.gpu_clock_mhz = 2500 + i % 150
            sample.fan_pct = 60 + i % 20
            sample.disk_write_mb_s = s["stats"]["disk_write_max_mb_s"] * (0.4 + (i % 5) / 10)
            sample.frametime_avg_ms = 1000.0 / base["fps"]
            sample.frametime_p1_ms = 1000.0 / s["stats"]["p1_low_fps"]
            sample.frametime_jitter = s["stats"]["jitter"]
            samples.append(sample)
        store.insert_samples(sid, samples)
        for kind, source, event_id, message in s["faults"]:
            store.insert_fault(sid, s["started"] + s["duration"] / 2, kind, source,
                               event_id, message)
        store.finalize_session(sid, s["stats"],
                               ended_at=s["started"] + s["duration"])
    store.close()

    env_common = {"APPDATA": str(DEMO_APPDATA), "PYTHONPATH": str(ROOT / "src")}
    reports = [("report", "1"), ("report", "2"), ("report", "3"), ("report", "--last", "3"),
               ("sessions",)]
    for args in reports:
        out = subprocess.run([sys.executable, "-m", "gpm", *args], env=env_common,
                             capture_output=True, text=True)
        print(f"$ gpm {' '.join(args)}\n{out.stdout.strip()}\n")

    names = {"session_1_elden_ring": "demo_session_elden_ring",
             "session_2_starfield": "demo_session_starfield",
             "session_3_counter-strike 2": "demo_session_cs2",
             "sessions_recap": "demo_sessions_recap"}
    for md in (DEMO_APPDATA / "gpm" / "reports").glob("*.md"):
        (HERE / f"{names.get(md.stem, md.stem)}.md").write_text(
            md.read_text(encoding="utf-8"), encoding="utf-8")
    print("Rapports copiés dans examples/ :")
    for md in sorted(HERE.glob("demo_*.md")):
        print(f"  {md.name}")


if __name__ == "__main__":
    main()
