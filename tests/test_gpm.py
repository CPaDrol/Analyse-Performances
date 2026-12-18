import time

from gpm.analysis.rules import SessionStats, analyze
from gpm.storage import Store
from gpm.collectors.base import Sample


def make_stats(**kw) -> SessionStats:
    base = dict(game="cyberpunk2077", duration_s=3600.0)
    base.update(kw)
    return SessionStats(**base)


class TestRules:
    def test_healthy_gpu_bound_session_is_info_only(self):
        findings = analyze(make_stats(
            avg_fps=95.0, p1_low_fps=78.0, cpu_avg=45.0, gpu_avg=97.0,
            gpu_temp_max=72.0, vram_used_max_mb=6_000, vram_total_mb=8_192,
            ram_max_pct=60.0,
        ))
        assert all(f.severity == "info" for f in findings)
        titles = [f.title for f in findings]
        assert any("GPU-bound" in t for t in titles)
        assert any("Fluidité" in t for t in titles)

    def test_cpu_bottleneck_warns_with_recommendations(self):
        findings = analyze(make_stats(
            avg_fps=55.0, cpu_avg=95.0, cpu_max_core_avg=100.0, gpu_avg=60.0,
        ))
        cpu_findings = [f for f in findings if "CPU" in f.title]
        assert cpu_findings and cpu_findings[0].severity == "warning"
        assert "cpu_background" in cpu_findings[0].recommendation_ids

    def test_vram_saturation(self):
        findings = analyze(make_stats(
            gpu_avg=90.0, cpu_avg=50.0,
            vram_used_max_mb=8_100, vram_total_mb=8_192,
        ))
        assert any("VRAM" in f.title and f.severity == "warning" for f in findings)

    def test_thermal_critical_above_88(self):
        findings = analyze(make_stats(gpu_avg=95.0, cpu_avg=50.0, gpu_temp_max=90.0))
        thermal = [f for f in findings if "Température" in f.title]
        assert thermal and thermal[0].severity == "critical"

    def test_stutter_detected_on_low_p1(self):
        findings = analyze(make_stats(avg_fps=90.0, p1_low_fps=30.0))
        stutter = [f for f in findings if "stutter" in f.title.lower()
                   or "Chutes de FPS" in f.title]
        assert stutter and stutter[0].severity == "warning"

    def test_crash_is_critical(self):
        findings = analyze(make_stats(faults=[
            {"kind": "crash", "message": "app error", "ts": time.time()},
        ]))
        assert any(f.severity == "critical" and "Crash" in f.title for f in findings)

    def test_driver_reset_is_critical(self):
        findings = analyze(make_stats(faults=[
            {"kind": "gpu_driver_reset", "message": "TDR", "ts": time.time()},
        ]))
        assert any(f.severity == "critical" and "réinitialisé" in f.title for f in findings)

    def test_whea_is_critical(self):
        findings = analyze(make_stats(faults=[
            {"kind": "whea", "message": "cache hierarchy error", "ts": time.time()},
        ]))
        assert any(f.severity == "critical" and "WHEA" in f.title for f in findings)

    def test_ram_pressure(self):
        findings = analyze(make_stats(ram_max_pct=95.0))
        assert any("RAM" in f.title for f in findings)


class TestStorage:
    def test_roundtrip_session_and_samples(self, tmp_path):
        store = Store(tmp_path / "test.db")
        sid = store.start_session("game", "game.exe", 1234, time.time())
        samples = [Sample.now() for _ in range(5)]
        for i, s in enumerate(samples):
            s.cpu_total = 50.0 + i
            s.gpu_util = 90.0
            s.gpu_temp = 70.0
            s.fps = 60.0 + i
        store.insert_samples(sid, samples)
        store.finalize_session(sid, {
            "avg_fps": 62.0, "p1_low_fps": 60.0, "cpu_avg": 52.0,
            "gpu_avg": 90.0, "gpu_temp_max": 74.0, "vram_used_max_mb": 5000,
            "vram_total_mb": 8192, "ram_max_pct": 60.0,
            "disk_write_max_mb_s": 10.0, "cpu_max_core_avg": 70.0,
            "avg_frametime_ms": 16.6, "jitter": 0.1, "sample_count": 5,
            "throttle_seconds": 0.0, "meta": {"presentmon": False},
        }, ended_at=time.time() + 5400)
        row = store.get_session(sid)
        assert row is not None
        assert row["game"] == "game"
        assert row["avg_fps"] == 62.0
        assert len(store.session_samples(sid)) == 5
        stats = SessionStats.from_row(row, [])
        assert stats.duration_s > 0
        store.close()

    def test_faults_and_prune(self, tmp_path):
        store = Store(tmp_path / "test.db")
        sid = store.start_session("game", "game.exe", 1234, time.time())
        store.insert_fault(sid, time.time(), "crash", "Application Error", 1000, "boom")
        store.insert_fault(None, time.time() - 400 * 86400, "crash", "x", 1000, "old")
        assert len(store.session_faults(sid)) == 1
        store.finalize_session(sid, {"sample_count": 0})
        store.prune(retention_days=365)
        assert store.get_session(sid) is not None
        remaining = store._conn.execute(
            "SELECT COUNT(*) FROM faults WHERE session_id IS NULL"
        ).fetchone()[0]
        assert remaining == 0
        store.close()


class TestReport:
    def test_session_report_markdown_and_html(self, tmp_path):
        from gpm.report import render_session_markdown, markdown_to_html, write_report
        stats = make_stats(
            avg_fps=48.0, p1_low_fps=20.0, cpu_avg=93.0, cpu_max_core_avg=99.0,
            gpu_avg=60.0, gpu_temp_max=85.0, faults=[
                {"kind": "crash", "message": "crash", "ts": time.time()},
            ],
        )
        md = render_session_markdown(stats, "1 x crash/hang applicatif")
        assert "Crash" in md
        assert "Goulot" in md
        assert "Pistes d'amélioration" in md
        html_out = markdown_to_html(md)
        assert "<h1>" in html_out and "Réinitialisation" not in html_out
        md_path, html_path = write_report(md, tmp_path, "test_session")
        assert md_path.is_file() and html_path.is_file()

    def test_history_recap(self):
        from gpm.report import render_sessions_markdown
        rows = [
            {"game": "a", "started_at": 1_700_000_000.0, "ended_at": 1_700_003_600.0,
             "avg_fps": 100.0, "p1_low_fps": 80.0, "cpu_avg": 40.0, "gpu_avg": 95.0,
             "avg_frametime_ms": 10.0, "jitter": 0.05, "cpu_max_core_avg": 60.0,
             "gpu_temp_max": 70.0, "vram_used_max_mb": 5000.0, "vram_total_mb": 8192.0,
             "ram_max_pct": 55.0, "disk_write_max_mb_s": 5.0, "throttle_seconds": 0.0},
            {"game": "b", "started_at": 1_700_100_000.0, "ended_at": 1_700_102_000.0,
             "avg_fps": None, "p1_low_fps": None, "cpu_avg": None, "gpu_avg": None,
             "avg_frametime_ms": None, "jitter": None, "cpu_max_core_avg": None,
             "gpu_temp_max": None, "vram_used_max_mb": None, "vram_total_mb": None,
             "ram_max_pct": None, "disk_write_max_mb_s": None, "throttle_seconds": 0.0},
        ]
        md = render_sessions_markdown(rows)
        assert "| a |" in md and "| b |" in md


class TestConfig:
    def test_load_default_when_missing(self, tmp_path, monkeypatch):
        from gpm.config import load_config
        monkeypatch.delenv("APPDATA", raising=False)
        monkeypatch.setenv("HOME", str(tmp_path))
        cfg = load_config(tmp_path / "does_not_exist.toml")
        assert cfg.monitor.sample_interval == 2.0

    def test_load_custom(self, tmp_path):
        from gpm.config import load_config
        p = tmp_path / "config.toml"
        p.write_text(
            "[monitor]\nsample_interval = 4.0\n\n"
            "[games]\nknown = [\"Game.EXE\"]\n\n"
            "[analysis]\nllm_enabled = true\n",
            encoding="utf-8",
        )
        cfg = load_config(p)
        assert cfg.monitor.sample_interval == 4.0
        assert cfg.games == ["game"]
        assert cfg.analysis.llm_enabled is True


class TestSessionDetection:
    def test_detector_off_windows_returns_none(self):
        from gpm.session import GameDetector
        from gpm import session as session_mod
        detector = GameDetector(["game"])
        assert detector.detect() is None or session_mod.winapi.IS_WINDOWS

    def test_known_game_priority(self):
        from gpm.session import GameDetector, GameInfo
        from gpm import session as session_mod
        if session_mod.winapi.IS_WINDOWS:
            return
        class FakeApi:
            @staticmethod
            def get_foreground_window(): return 42
            @staticmethod
            def get_window_pid(hwnd): return 7
            @staticmethod
            def get_process_name(pid): return "MyGame.exe"
            @staticmethod
            def is_fullscreen(hwnd): return False
        original = session_mod.winapi
        session_mod.winapi = FakeApi
        try:
            info = GameDetector(["mygame"]).detect()
            assert info == GameInfo(exe="mygame.exe", pid=7, reason="known")
        finally:
            session_mod.winapi = original


class TestAggregate:
    def _stats(self, game, fps, cpu=None, gpu=None):
        return SessionStats(game=game, duration_s=1800.0, avg_fps=fps,
                            p1_low_fps=fps * 0.9 if fps else None,
                            cpu_avg=cpu, gpu_avg=gpu)

    def test_recurring_findings_and_counts(self):
        from gpm.analysis.aggregate import aggregate_game
        stats = [self._stats("starfield", fps, cpu=95.0, gpu=60.0)
                 for fps in (50.0, 50.0, 40.0, 40.0)]
        adv = aggregate_game("starfield", stats)
        assert adv.session_count == 4
        assert adv.avg_fps == 45.0
        assert adv.finding_counts["Goulot d'étranglement CPU"] == 4
        assert adv.finding_severity["Goulot d'étranglement CPU"] == "warning"
        assert "cpu_background" in adv.top_recommendation_ids()
        sev, title, count = adv.priority_findings()[0]
        assert title == "Goulot d'étranglement CPU" and count == 4 and sev == "warning"

    def test_fps_trend_down(self):
        from gpm.analysis.aggregate import aggregate_game
        stats = [self._stats("starfield", fps, cpu=95.0, gpu=60.0)
                 for fps in (50.0, 50.0, 40.0, 40.0)]
        adv = aggregate_game("starfield", stats)
        assert adv.fps_trend_pct is not None
        assert adv.fps_trend_pct < -2

    def test_healthy_game_has_no_action_plan(self):
        from gpm.analysis.aggregate import aggregate_game
        stats = [self._stats("cs2", fps, cpu=45.0, gpu=97.0)
                 for fps in (240.0, 240.5)]
        adv = aggregate_game("cs2", stats)
        assert adv.priority_findings() == []
        assert adv.top_recommendation_ids() == []
        assert abs(adv.fps_trend_pct) <= 2

    def test_game_filtering(self):
        from gpm.analysis.aggregate import aggregate_game
        stats = [self._stats("cs2", 240.0, cpu=45.0, gpu=97.0),
                 self._stats("starfield", 47.0, cpu=95.0, gpu=60.0)]
        adv = aggregate_game("cs2", stats)
        assert adv.session_count == 1 and adv.avg_fps == 240.0

    def test_collect_session_stats_oldest_first(self, tmp_path):
        from gpm.analysis.aggregate import collect_session_stats
        from gpm.storage import Store
        store = Store(tmp_path / "agg.db")
        ids = []
        for i in range(3):
            ids.append(store.start_session("game", "game.exe", 1, time.time() + i * 3600))
            store.finalize_session(ids[-1], {"avg_fps": 60.0 + i},
                                   ended_at=time.time() + i * 3600 + 600)
        collected = collect_session_stats(store)
        store.close()
        assert [s.avg_fps for s in collected] == [60.0, 61.0, 62.0]


class TestGui:
    def _db(self, tmp_path):
        from gpm.storage import Store
        db = tmp_path / "gui.db"
        store = Store(db)
        sid = store.start_session("starfield", "Starfield.exe", 1, time.time() - 3600)
        store.finalize_session(sid, {
            "avg_fps": 47.0, "p1_low_fps": 19.0, "cpu_avg": 93.0,
            "cpu_max_core_avg": 100.0, "gpu_avg": 61.0,
        }, ended_at=time.time())
        store.close()
        return db

    def test_dashboard_renders_session_and_advice(self, tmp_path):
        from gpm.gui import GuiApp
        app = GuiApp(self._db(tmp_path))
        status, ctype, body = app.route("/")
        assert status == 200 and ctype.startswith("text/html")
        assert "starfield" in body
        assert "Goulot d&#x27;étranglement CPU" in body or "Goulot" in body
        assert "Plan d&#x27;action" in body or "Plan d'action" in body
        assert "Fermer les processus" in body

    def test_dashboard_live_session(self, tmp_path):
        from gpm.gui import GuiApp
        from gpm.storage import Store
        db = tmp_path / "live.db"
        store = Store(db)
        store.start_session("cs2", "cs2.exe", 2, time.time() - 600)
        store.close()
        _, _, body = GuiApp(db).route("/")
        assert "EN COURS" in body and 'data-live="1"' in body

    def test_unknown_route_404(self, tmp_path):
        from gpm.gui import GuiApp
        status, _, _ = GuiApp(self._db(tmp_path)).route("/inconnu")
        assert status == 404

    def test_cli_parser_has_gui(self):
        from gpm.cli import build_parser
        args = build_parser().parse_args(["gui", "--port", "9000"])
        assert args.command == "gui" and args.port == 9000


class TestCrashLog:
    def test_report_crash_writes_error_log(self, tmp_path):
        import gpm.cli as cli_mod
        from gpm.config import Config
        cfg = Config(data_dir=tmp_path)
        try:
            raise RuntimeError("boom diagnostic")
        except RuntimeError:
            cli_mod._report_crash(cfg, "gui")
        log = (tmp_path / "error.log").read_text(encoding="utf-8")
        assert "gpm gui" in log and "boom diagnostic" in log

    def test_main_returns_1_on_command_failure(self, tmp_path, monkeypatch):
        import gpm.cli as cli_mod
        from gpm.config import Config
        cfg = Config(data_dir=tmp_path)

        def boom(cfg, args):
            raise RuntimeError("kaput")

        class Args:
            func = staticmethod(boom)
            command = "gui"
        monkeypatch.setattr(cli_mod, "load_config", lambda: cfg)
        monkeypatch.setattr(cli_mod, "build_parser",
                            lambda: type("P", (), {"parse_args": lambda self, a=None: Args})())
        assert cli_mod.main(["gui"]) == 1
        assert "kaput" in (tmp_path / "error.log").read_text(encoding="utf-8")


class TestPresentMonSetup:
    def test_find_presentmon_explicit_path(self, tmp_path):
        from gpm.config import PresentMonConfig
        from gpm.presentmon_setup import find_presentmon

        class Cfg:
            presentmon = PresentMonConfig(exe=str(tmp_path / "missing.exe"))
        assert find_presentmon(Cfg()) is None
        exe = tmp_path / "PresentMon.exe"
        exe.write_text("x")
        Cfg.presentmon = PresentMonConfig(exe=str(exe))
        assert find_presentmon(Cfg()) == str(exe)

    def test_ensure_returns_none_off_windows_when_not_found(self, tmp_path, monkeypatch):
        import sys as _sys
        from gpm.config import Config
        from gpm.presentmon_setup import ensure_presentmon
        if _sys.platform == "win32":
            return
        cfg = Config(data_dir=tmp_path)
        monkeypatch.delenv("APPDATA", raising=False)
        assert ensure_presentmon(cfg) is None

    def test_cli_parser_has_setup_presentmon(self):
        from gpm.cli import build_parser
        args = build_parser().parse_args(["setup-presentmon"])
        assert args.command == "setup-presentmon"

    def test_config_auto_download(self, tmp_path):
        from gpm.config import load_config
        p = tmp_path / "config.toml"
        p.write_text("[presentmon]\nauto_download = false\n", encoding="utf-8")
        cfg = load_config(p)
        assert cfg.presentmon.auto_download is False
        p2 = tmp_path / "empty.toml"
        p2.write_text("", encoding="utf-8")
        assert load_config(p2).presentmon.auto_download is True
