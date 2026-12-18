"""gpm command line interface."""
from __future__ import annotations

import argparse
import logging
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from .analysis.llm import synthesize
from .analysis.rules import SessionStats
from .config import Config, default_config_path, load_config, write_default_config
from .faults import summarize as summarize_faults
from .monitor import run_monitor
from .report import (render_session_markdown, render_sessions_markdown,
                     session_findings, write_report)
from .storage import Store

log = logging.getLogger("gpm")


class _FaultLike:
    def __init__(self, d: dict) -> None:
        self.kind = d.get("kind", "")
        self.source = d.get("source", "")
        self.event_id = d.get("event_id")
        self.message = d.get("message", "")


def _open_store(cfg: Config) -> Store:
    return Store(cfg.resolved_data_dir / "sessions.db")


def cmd_monitor(cfg: Config, args) -> int:
    store = _open_store(cfg)
    log.info("gpm monitor démarre (données : %s)", cfg.resolved_data_dir)
    try:
        run_monitor(cfg, store)
    except KeyboardInterrupt:
        log.info("interrompu")
    finally:
        store.close()
    return 0


def _stats_from_row(store: Store, row) -> SessionStats:
    faults = [
        {"kind": f["kind"], "source": f["source"], "event_id": f["event_id"],
         "message": f["message"], "ts": f["ts"]}
        for f in store.session_faults(row["id"])
    ]
    return SessionStats.from_row(row, faults)


def cmd_report(cfg: Config, args) -> int:
    store = _open_store(cfg)
    try:
        if args.session is not None:
            row = store.get_session(args.session)
            if row is None:
                print(f"Session {args.session} introuvable.")
                return 1
            rows = [row]
            name = f"session_{args.session}_{row['game']}"
        else:
            rows = store.list_sessions(limit=args.last or 1)
            if not rows:
                print("Aucune session enregistrée. Lancez d'abord `gpm monitor`.")
                return 1
            name = "sessions_recap" if len(rows) > 1 else f"session_{rows[0]['id']}_{rows[0]['game']}"

        llm_text = None
        if cfg.analysis.llm_enabled:
            if len(rows) > 1:
                payload = [dict(r) for r in rows]
                llm_text = synthesize({"historique": payload}, [], cfg.analysis.api_key,
                                      cfg.analysis.llm_model)
            else:
                stats = _stats_from_row(store, rows[0])
                findings = [f.to_dict() for f in session_findings(stats)]
                payload = {k: v for k, v in vars(stats).items() if k != "faults"}
                llm_text = synthesize(payload, findings, cfg.analysis.api_key,
                                      cfg.analysis.llm_model)
            if llm_text is None:
                print("Note : synthèse IA indisponible (clé API absente ou appel échoué).")

        if len(rows) > 1:
            md = render_sessions_markdown(rows, llm_text)
        else:
            stats = _stats_from_row(store, rows[0])
            faults_summary = summarize_faults([
                _FaultLike(f) for f in stats.faults
            ])
            md = render_session_markdown(stats, faults_summary, llm_text)

        out_dir = Path(cfg.report.output_dir) if cfg.report.output_dir else cfg.resolved_data_dir / "reports"
        md_path, html_path = write_report(md, out_dir, name)
        print(f"Rapport : {md_path}")
        print(f"Rapport : {html_path}")
        return 0
    finally:
        store.close()


def cmd_sessions(cfg: Config, args) -> int:
    store = _open_store(cfg)
    try:
        rows = store.list_sessions(limit=args.limit)
        if not rows:
            print("Aucune session enregistrée.")
            return 0
        print(f"{'ID':>4}  {'Début':<16}  {'Jeu':<24}  {'Durée':>7}  FPS")
        for r in rows:
            started = time.strftime("%d/%m/%Y %H:%M", time.localtime(r["started_at"]))
            duration = ((r["ended_at"] or 0) - (r["started_at"] or 0)) / 60
            fps = f"{r['avg_fps']:.0f}" if r["avg_fps"] else "-"
            print(f"{r['id']:>4}  {started:<16}  {r['game'][:24]:<24}  {duration:>5.0f}m  {fps}")
        return 0
    finally:
        store.close()


def cmd_status(cfg: Config, args) -> int:
    print(f"Config    : {cfg.config_path or default_config_path()}"
          f"{' (absente, défauts utilisés)' if not (cfg.config_path and cfg.config_path.is_file()) else ''}")
    print(f"Stockage  : {cfg.resolved_data_dir / 'sessions.db'}")
    print(f"Clé API   : {'configurée' if cfg.analysis.api_key else 'non configurée (MISTRAL_API_KEY)'}")
    print(f"Synthèse IA : {'activée' if cfg.analysis.llm_enabled else 'désactivée'}")
    try:
        from .collectors.gpu_nvidia import GpuNvidiaCollector
        gpu = GpuNvidiaCollector()
        print(f"GPU NVML  : {gpu.name if gpu.available else 'non détecté'}")
        gpu.close()
    except Exception:
        print("GPU NVML  : non détecté")
    try:
        from .presentmon_setup import find_presentmon
        pm = find_presentmon(cfg)
        if pm:
            print(f"PresentMon: {pm}")
        elif cfg.presentmon.auto_download:
            print("PresentMon: absent — sera téléchargé automatiquement à la "
                  "première session (ou lancez `gpm setup-presentmon`)")
        else:
            print("PresentMon: introuvable (frametimes désactivés)")
    except Exception:
        print("PresentMon: introuvable (frametimes désactivés)")
    return 0


def cmd_gui(cfg: Config, args) -> int:
    from .gui import run_gui
    return run_gui(cfg.resolved_data_dir / "sessions.db", port=args.port)


def cmd_setup_presentmon(cfg: Config, args) -> int:
    from .presentmon_setup import download_presentmon, find_presentmon
    found = find_presentmon(cfg)
    if found:
        print(f"PresentMon déjà disponible : {found}")
        return 0
    if not cfg.presentmon.auto_download:
        print("auto_download est désactivé ; installez PresentMon manuellement "
              "(https://github.com/GameTechDev/PresentMon/releases) et renseignez "
              "[presentmon] exe dans le fichier de config.")
        return 1
    dest = cfg.resolved_data_dir / "PresentMon"
    print("Téléchargement de PresentMon (Intel GameTechDev)...")
    downloaded = download_presentmon(dest)
    if downloaded is None:
        print("Échec du téléchargement. Téléchargez-le manuellement depuis "
              "https://github.com/GameTechDev/PresentMon/releases (v1.7.1, "
              "'PresentMon-1.7.1-x64.exe') et renseignez [presentmon] exe dans "
              "le fichier de config.")
        return 1
    print(f"Installé : {downloaded}")
    return 0


def cmd_init_config(cfg: Config, args) -> int:
    path = write_default_config(Path(args.path) if args.path else None)
    print(f"Config par défaut écrite : {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="gpm", description="Moniteur de performances de jeu")
    sub = p.add_subparsers(dest="command", required=True)

    m = sub.add_parser("monitor", help="boucle de monitoring en arrière-plan")
    m.set_defaults(func=cmd_monitor)

    r = sub.add_parser("report", help="générer un rapport de session")
    r.add_argument("session", nargs="?", type=int, help="ID de session")
    r.add_argument("--last", type=int, help="récapitulatif des N dernières sessions")
    r.set_defaults(func=cmd_report)

    s = sub.add_parser("sessions", help="lister les sessions")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(func=cmd_sessions)

    st = sub.add_parser("status", help="état de la configuration")
    st.set_defaults(func=cmd_status)

    g = sub.add_parser("gui", help="tableau de bord graphique dans le navigateur")
    g.add_argument("--port", type=int, default=8765)
    g.set_defaults(func=cmd_gui)

    pm_cmd = sub.add_parser("setup-presentmon",
                            help="télécharger/installer PresentMon (FPS, 1% low)")
    pm_cmd.set_defaults(func=cmd_setup_presentmon)

    i = sub.add_parser("init-config", help="écrire un fichier de config par défaut")
    i.add_argument("path", nargs="?", help="chemin cible (défaut : chemin standard)")
    i.set_defaults(func=cmd_init_config)
    return p


def _report_crash(cfg: Config, command: str) -> None:
    """Write the traceback to error.log and keep a frozen console open.

    Without this, an exe that crashes at startup closes its console window
    instantly and the error is invisible (the 'flashing window' bug).
    """
    tb = traceback.format_exc()
    log_path: Path | None = None
    try:
        log_dir = cfg.resolved_data_dir
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "error.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat(timespec='seconds')}] "
                    f"gpm {command}\n{tb}\n")
    except OSError:
        pass
    print(f"\nERREUR : « gpm {command} » a échoué.")
    if log_path is not None:
        print(f"Détails écrits dans : {log_path}")
    traceback.print_exc()
    if getattr(sys, "frozen", False):
        try:
            input("\nAppuyez sur Entrée pour fermer cette fenêtre...")
        except (EOFError, OSError):
            pass


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args(argv)
    cfg = load_config()
    try:
        return args.func(cfg, args)
    except Exception:
        _report_crash(cfg, args.command)
        return 1


if __name__ == "__main__":
    sys.exit(main())
