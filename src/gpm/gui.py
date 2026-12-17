"""Local web dashboard: loopback-only HTTP server + default browser.

`gpm gui` starts a tiny server bound to 127.0.0.1 and opens the dashboard.
No new dependency (stdlib http.server only); the page is fully server-rendered
and auto-reloads while a game session is live.
"""
from __future__ import annotations

import html
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .analysis.aggregate import GameAdvice, aggregate_game
from .analysis.recommendations import RECOMMENDATIONS
from .analysis.rules import SessionStats, analyze
from .storage import Store

_SEV_CLASS = {"critical": "crit", "warning": "warn", "info": "ok"}
_SEV_ICON = {"critical": "🔴", "warning": "🟠", "info": "🟢"}
_DETAIL_LIMIT = 15

_CSS = """
body{font-family:'Segoe UI',system-ui,sans-serif;margin:0;background:#0f1419;color:#d7dde4;}
header{background:#161b22;padding:16px 24px;border-bottom:2px solid #76b900;}
h1{margin:0;font-size:1.4rem;color:#e6edf3;}
.sub{color:#8b949e;font-size:.85rem;margin-top:2px;}
main{max-width:1000px;margin:0 auto;padding:8px 24px 60px;}
h2{font-size:1.05rem;margin:28px 0 10px;color:#e6edf3;border-bottom:1px solid #30363d;padding-bottom:6px;}
.card{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:14px 18px;margin:12px 0;}
.card h3{margin:0 0 4px;font-size:1.02rem;color:#e6edf3;}
.meta{color:#8b949e;font-size:.82rem;margin-bottom:10px;}
h4{margin:14px 0 4px;font-size:.88rem;color:#adbac7;}
.metrics{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0;}
.m{background:#0f1419;border:1px solid #30363d;border-radius:6px;padding:6px 12px;min-width:70px;text-align:center;}
.m b{display:block;font-size:1.02rem;color:#e6edf3;}
.m span{font-size:.7rem;color:#8b949e;}
.badge{font-size:.7rem;padding:2px 8px;border-radius:10px;vertical-align:middle;margin-left:6px;}
.badge.ok{background:#1a3a2a;color:#56d364;}
.badge.warn{background:#3d2e00;color:#d29922;}
.badge.crit{background:#3d1114;color:#f85149;}
.badge.live{background:#0d2436;color:#58a6ff;}
.findings{list-style:none;padding:0;margin:8px 0 0;}
.findings>li{border-left:3px solid #30363d;padding:6px 0 6px 10px;margin:8px 0;}
.findings>li.ok{border-color:#56d364;}
.findings>li.warn{border-color:#d29922;}
.findings>li.crit{border-color:#f85149;}
.findings p{margin:4px 0;color:#adbac7;font-size:.85rem;}
.findings.compact>li{padding:2px 0 2px 10px;margin:5px 0;}
.count{color:#8b949e;font-size:.74rem;}
.recs{margin:6px 0 0;padding-left:20px;}
.recs li{margin:7px 0;font-size:.84rem;color:#d7dde4;}
.recs p{margin:2px 0;color:#8b949e;font-size:.8rem;}
.cat{color:#58a6ff;font-size:.7rem;border:1px solid #1f6feb;border-radius:8px;padding:1px 6px;margin-left:6px;}
table{width:100%;border-collapse:collapse;background:#161b22;border-radius:8px;overflow:hidden;}
th,td{padding:8px 10px;text-align:left;border-bottom:1px solid #30363d;font-size:.84rem;}
th{background:#1c2128;color:#8b949e;}
a{color:#58a6ff;text-decoration:none;}
a:hover{text-decoration:underline;}
.trend{font-size:.78rem;color:#8b949e;}
.trend.up{color:#56d364;}
.trend.down{color:#f85149;}
.live{background:#0d2436;border:1px solid #1f6feb;color:#79c0ff;border-radius:8px;padding:10px 14px;margin:12px 0;}
.faults{color:#f85149;font-size:.84rem;}
footer{color:#484f58;font-size:.74rem;text-align:center;margin:30px 0;}
"""


def _esc(value) -> str:
    return html.escape(str(value))


def _fmt(value, suffix: str = "", digits: int = 0) -> str:
    if value is None:
        return "n/d"
    return f"{value:.{digits}f}{suffix}"


class GuiApp:
    """Read-only dashboard over a sessions database."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)

    def route(self, path: str) -> tuple[int, str, str]:
        if path in ("/", "/index.html"):
            return 200, "text/html; charset=utf-8", self.render_dashboard()
        return 404, "text/plain; charset=utf-8", "introuvable"

    def render_dashboard(self) -> str:
        store = Store(self.db_path)
        try:
            rows = store.list_sessions(limit=50, include_open=True)
            sessions = []
            for row in rows:
                faults = [dict(f) for f in store.session_faults(row["id"])]
                stats = SessionStats.from_row(row, faults)
                sessions.append({
                    "row": row, "stats": stats, "faults": faults,
                    "findings": [] if row["ended_at"] is None else analyze(stats),
                    "live": row["ended_at"] is None,
                })
            game_names = []
            by_game: dict[str, list] = {}
            for s in reversed(sessions):
                game = s["row"]["game"]
                if game not in by_game:
                    by_game[game] = []
                    game_names.append(game)
                by_game[game].append(s)
            game_cards = "".join(
                self._render_game_card(aggregate_game(
                    game, [s["stats"] for s in by_game[game]]))
                for game in game_names)
            table_rows = self._render_table(sessions)
            detail_cards = "".join(
                self._render_session_card(s) for s in sessions[:_DETAIL_LIMIT])
            live_banner = "".join(
                f'<div class="live">🔴 Session en cours : <b>{_esc(s["row"]["game"])}</b> '
                f'(depuis {_fmt((time.time() - s["row"]["started_at"]) / 60)} min)</div>'
                for s in sessions if s["live"])
            live_attr = "1" if live_banner else "0"
            return self._page(live_attr, live_banner, game_cards, table_rows, detail_cards,
                              self.db_path)
        finally:
            store.close()

    @staticmethod
    def _page(live_attr: str, live_banner: str, game_cards: str, table_rows: str,
              detail_cards: str, db_path: Path) -> str:
        return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>gpm — Performances de jeu</title>
<style>{_CSS}</style></head>
<body data-live="{live_attr}">
<header><h1>🎮 gpm — Performances de jeu</h1>
<div class="sub">Tableau de bord local — données : {_esc(db_path)}</div></header>
<main>
{live_banner}
<h2>💡 Conseils par jeu</h2>
{game_cards or '<p class="meta">Aucune session terminée pour le moment.</p>'}
<h2>📋 Historique des sessions</h2>
<table><tr><th>Début</th><th>Jeu</th><th>Durée</th><th>FPS</th><th>1% low</th>
<th>CPU</th><th>GPU</th><th>Alertes</th></tr>{table_rows}</table>
<h2>🔎 Détail des sessions</h2>
{detail_cards or '<p class="meta">Aucune session enregistrée.</p>'}
<footer>gpm — rafraîchissement auto pendant une session live · Ctrl+C dans le terminal pour arrêter</footer>
</main>
<script>if(document.body.dataset.live==="1")setTimeout(()=>location.reload(),15000)</script>
</body></html>"""

    def _render_table(self, sessions: list[dict]) -> str:
        out = ""
        for s in sessions:
            row = s["row"]
            alerts = sum(1 for f in s["findings"] if f.severity != "info")
            started = datetime.fromtimestamp(row["started_at"]).strftime("%d/%m %H:%M")
            duration = ((row["ended_at"] or time.time()) - row["started_at"]) / 60
            fps = "…" if s["live"] else _fmt(row["avg_fps"])
            out += (f'<tr><td><a href="#session-{row["id"]}">{started}</a></td>'
                    f'<td>{_esc(row["game"])}</td><td>{_fmt(duration)} min</td>'
                    f'<td>{fps}</td><td>{_fmt(row["p1_low_fps"])}</td>'
                    f'<td>{_fmt(row["cpu_avg"], "%")}</td><td>{_fmt(row["gpu_avg"], "%")}</td>'
                    f'<td>{alerts}</td></tr>')
        return out

    def _render_session_card(self, s: dict) -> str:
        row, stats, findings = s["row"], s["stats"], s["findings"]
        alerts = [f for f in findings if f.severity != "info"]
        if s["live"]:
            badge = '<span class="badge live">EN COURS</span>'
        elif any(f.severity == "critical" for f in findings):
            badge = '<span class="badge crit">CRITIQUE</span>'
        elif alerts:
            badge = f'<span class="badge warn">{len(alerts)} alerte(s)</span>'
        else:
            badge = '<span class="badge ok">OK</span>'
        started = datetime.fromtimestamp(row["started_at"]).strftime("%d/%m %H:%M")
        duration = ((row["ended_at"] or time.time()) - row["started_at"]) / 60
        metrics = [
            ("FPS moyen", _fmt(stats.avg_fps)),
            ("1% low", _fmt(stats.p1_low_fps)),
            ("CPU", _fmt(stats.cpu_avg, "%")),
            ("GPU", _fmt(stats.gpu_avg, "%")),
            ("Temp. GPU", _fmt(stats.gpu_temp_max, "°C")),
            ("VRAM", _fmt(stats.vram_used_max_mb / 1024 if stats.vram_used_max_mb else None, " Go", 1)),
            ("RAM", _fmt(stats.ram_max_pct, "%")),
        ]
        metrics_html = "".join(f'<div class="m"><b>{v}</b><span>{_esc(k)}</span></div>'
                               for k, v in metrics)
        findings_html = "".join(
            f'<li class="{_SEV_CLASS[f.severity]}">'
            f'<b>{_SEV_ICON[f.severity]} {_esc(f.title)}</b>'
            f'<p>{_esc(f.detail)}</p>{self._recs_html(f.recommendation_ids)}</li>'
            for f in findings)
        faults_html = ""
        if s["faults"]:
            kinds: dict[str, int] = {}
            for f in s["faults"]:
                kinds[f.get("kind", "?")] = kinds.get(f.get("kind", "?"), 0) + 1
            summary = ", ".join(f"{c} x {k}" for k, c in kinds.items())
            faults_html = f'<p class="faults">⚠️ Défaillances : {_esc(summary)}</p>'
        return (f'<article class="card" id="session-{row["id"]}">'
                f'<h3>{_esc(row["game"])} {badge}</h3>'
                f'<div class="meta">{started} · {_fmt(duration)} min</div>'
                f'<div class="metrics">{metrics_html}</div>{faults_html}'
                f'<ul class="findings">{findings_html}</ul></article>')

    def _render_game_card(self, adv: GameAdvice) -> str:
        if adv.fps_trend_pct is None:
            trend = '<span class="trend">→ tendance n/d</span>'
        elif adv.fps_trend_pct > 2:
            trend = f'<span class="trend up">▲ +{adv.fps_trend_pct:.0f}%</span>'
        elif adv.fps_trend_pct < -2:
            trend = f'<span class="trend down">▼ {adv.fps_trend_pct:.0f}%</span>'
        else:
            trend = '<span class="trend">→ stable</span>'
        findings = "".join(
            f'<li class="{_SEV_CLASS[sev]}"><b>{_SEV_ICON[sev]} {_esc(title)}</b>'
            f' <span class="count">{count}/{adv.session_count} sessions</span></li>'
            for sev, title, count in adv.priority_findings())
        if not findings:
            findings = '<li class="ok">🟢 Aucun problème récurrent détecté</li>'
        recs = self._recs_html(adv.top_recommendation_ids(), ordered=True)
        hours = adv.total_playtime_s / 3600
        return (f'<article class="card game"><h3>{_esc(adv.game)} {trend}</h3>'
                f'<div class="meta">{adv.session_count} session(s) · {hours:.1f} h de jeu · '
                f'FPS moyen {_fmt(adv.avg_fps)} · CPU {_fmt(adv.avg_cpu, "%")} · '
                f'GPU {_fmt(adv.avg_gpu, "%")}</div>'
                f'<h4>Problèmes récurrents</h4><ul class="findings compact">{findings}</ul>'
                f'<h4>Plan d\'action recommandé</h4>{recs}</article>')

    @staticmethod
    def _recs_html(rec_ids: list[str], ordered: bool = False) -> str:
        items = []
        for rid in rec_ids:
            rec = RECOMMENDATIONS.get(rid)
            if not rec:
                continue
            items.append(f'<li><b>{_esc(rec["title"])}</b>'
                         f'<span class="cat">{_esc(rec["category"])}</span>'
                         f'<p>{_esc(rec["detail"])}</p></li>')
        if not items:
            return '<p class="meta">Aucune recommandation spécifique.</p>'
        tag = "ol" if ordered else "ul"
        return f'<{tag} class="recs">{"".join(items)}</{tag}>'


def _make_handler(app: GuiApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = urlparse(self.path).path
            try:
                status, ctype, body = app.route(path)
            except Exception:
                status, ctype = 500, "text/plain; charset=utf-8"
                body = "Erreur interne du tableau de bord."
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def log_message(self, *args) -> None:
            pass

    return Handler


def run_gui(db_path: Path, port: int = 8765) -> int:
    app = GuiApp(Path(db_path))
    httpd = None
    for candidate in [port + i for i in range(10)]:
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", candidate), _make_handler(app))
            break
        except OSError:
            continue
    if httpd is None:
        print(f"Impossible d'ouvrir un port local à partir de {port}.")
        return 1
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    print(f"Tableau de bord : {url}  (Ctrl+C pour arrêter)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0
