"""Report generation: Markdown and standalone HTML, stdlib only."""
from __future__ import annotations

import html
from pathlib import Path

from .analysis.recommendations import format_recommendation
from .analysis.rules import Finding, SessionStats, analyze
from .faults import summarize as summarize_faults

_SEV_ORDER = {"critical": 0, "warning": 1, "info": 2}
_SEV_COLOR = {"critical": "#c0392b", "warning": "#d68910", "info": "#1e8449"}


def _fmt(v, suffix="") -> str:
    return "n/d" if v is None else f"{v:.1f}{suffix}" if isinstance(v, float) else f"{v}{suffix}"


def session_findings(stats: SessionStats) -> list[Finding]:
    return sorted(analyze(stats), key=lambda f: _SEV_ORDER.get(f.severity, 9))


def render_session_markdown(stats: SessionStats, faults_summary: str,
                            llm_text: str | None = None) -> str:
    lines = [f"# Session : {stats.game}", ""]
    lines.append(f"- Durée : {stats.duration_s / 60:.0f} min")
    lines.append(f"- FPS moyen : {_fmt(stats.avg_fps)}, 1% low : {_fmt(stats.p1_low_fps)}")
    lines.append(f"- CPU moyen : {_fmt(stats.cpu_avg, '%')}, GPU moyen : {_fmt(stats.gpu_avg, '%')}")
    lines.append(f"- Temp. GPU max : {_fmt(stats.gpu_temp_max, '°C')}")
    lines.append(f"- VRAM max : {_fmt(stats.vram_used_max_mb / 1024 if stats.vram_used_max_mb else None, ' Go')}")
    lines.append(f"- RAM max : {_fmt(stats.ram_max_pct, '%')}")
    lines.append(f"- Défaillances : {faults_summary}")
    lines.append("")

    findings = session_findings(stats)
    if findings:
        lines.append("## Constats")
        lines.append("")
        for f in findings:
            icon = {"critical": "🔴", "warning": "🟠", "info": "🟢"}.get(f.severity, "•")
            lines.append(f"### {icon} {f.title}")
            lines.append(f.detail)
            if f.recommendation_ids:
                lines.append("")
                lines.append("**Pistes d'amélioration :**")
                for rid in f.recommendation_ids:
                    rec = format_recommendation(rid)
                    if rec:
                        lines.append(f"- {rec}")
            lines.append("")

    if llm_text:
        lines.append("## Synthèse IA")
        lines.append("")
        lines.append(llm_text)
        lines.append("")
    return "\n".join(lines)


def render_sessions_markdown(rows: list, llm_text: str | None = None) -> str:
    lines = ["# Historique des sessions", ""]
    if not rows:
        lines.append("_Aucune session enregistrée._")
        return "\n".join(lines)
    lines.append("| Jeu | Date | Durée | FPS moy | 1% low | CPU | GPU | Constats |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        started = r["started_at"]
        if isinstance(started, (int, float)):
            from datetime import datetime
            date = datetime.fromtimestamp(started).strftime("%d/%m %H:%M")
        else:
            date = str(started)
        duration = ((r["ended_at"] or 0) - (r["started_at"] or 0)) / 60
        findings = analyze(SessionStats.from_row(r))
        warnings = sum(1 for f in findings if f.severity != "info")
        lines.append(
            f"| {r['game']} | {date} | {duration:.0f} min | {_fmt(r['avg_fps'], '')} "
            f"| {_fmt(r['p1_low_fps'], '')} | {_fmt(r['cpu_avg'], '%')} "
            f"| {_fmt(r['gpu_avg'], '%')} | {warnings} alerte(s) |"
        )
    if llm_text:
        lines += ["", "## Synthèse IA", "", llm_text]
    return "\n".join(lines)


_MD_TEMPLATE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>{title}</title>
<style>
body {{ font-family: -apple-system, 'Segoe UI', sans-serif; max-width: 900px;
       margin: 2rem auto; color: #222; line-height: 1.55; padding: 0 1rem; }}
h1 {{ border-bottom: 2px solid #76b900; padding-bottom: .3rem; }}
h3 {{ margin-bottom: .2rem; }}
pre {{ background: #f6f6f6; padding: .8rem; border-radius: 6px; white-space: pre-wrap; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: .35rem .6rem; text-align: left; }}
th {{ background: #f0f0f0; }}
code {{ background: #f0f0f0; padding: 0 .25rem; border-radius: 3px; }}
</style></head><body>
{body}
</body></html>
"""


def markdown_to_html(md: str, title: str = "Rapport de performance") -> str:
    """Tiny Markdown -> HTML (headings, tables, lists, bold, code)."""
    out: list[str] = []
    in_table, in_list = False, False
    for line in md.splitlines():
        stripped = line.strip()
        def close_table() -> None:
            nonlocal in_table
            if in_table:
                out.append("</table>")
                in_table = False
        def close_list() -> None:
            nonlocal in_list
            if in_list:
                out.append("</ul>")
                in_list = False
        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            if not in_table:
                close_list()
                out.append("<table>")
                in_table = True
                out.append("<tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in cells) + "</tr>")
            else:
                out.append("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in cells) + "</tr>")
            continue
        close_table()
        if stripped.startswith("### "):
            close_list()
            out.append(f"<h3>{html.escape(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            close_list()
            out.append(f"<h2>{html.escape(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            close_list()
            out.append(f"<h1>{html.escape(stripped[2:])}</h1>")
        elif stripped.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            text = stripped[2:]
            text = _inline_md(text)
            out.append(f"<li>{text}</li>")
        else:
            close_list()
            if stripped:
                out.append(f"<p>{_inline_md(html.escape(stripped))}</p>")
    if in_table:
        out.append("</table>")
    if in_list:
        out.append("</ul>")
    return _MD_TEMPLATE.format(title=html.escape(title), body="\n".join(out))


def _inline_md(text: str) -> str:
    import re
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


def write_report(md: str, out_dir: Path, name: str) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"{name}.md"
    html_path = out_dir / f"{name}.html"
    md_path.write_text(md, encoding="utf-8")
    html_path.write_text(markdown_to_html(md), encoding="utf-8")
    return md_path, html_path


__all__ = [
    "session_findings", "render_session_markdown", "render_sessions_markdown",
    "markdown_to_html", "write_report", "summarize_faults",
]
