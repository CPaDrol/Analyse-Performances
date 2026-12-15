"""Fault detection from the Windows Event Log (wevtutil, no extra dependency).

Queried kinds:
- game crash        : Application log, Event ID 1000 (app error), 1001 (WER),
                      1002 (app hang)
- WHEA hardware err : System log, Microsoft-Windows-Kernel-WHEA / WHEA-Logger
                      events (Event ID 18, 19, 46, 47 and friends)
- GPU driver reset  : System log, provider 'Display', Event ID 4101
"""
from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone

IS_WINDOWS = False
try:  # pragma: no cover
    import winreg  # noqa: F401
    IS_WINDOWS = True
except ImportError:
    pass


@dataclass(frozen=True)
class FaultEvent:
    ts: float
    kind: str      # "crash" | "whea" | "gpu_driver_reset"
    source: str
    event_id: int
    message: str


_QUERIES = {
    "crash": (
        "Application",
        "*[System[(EventID=1000 or EventID=1001 or EventID=1002)]]",
    ),
    "whea": (
        "System",
        "*[System[Provider[@Name='Microsoft-Windows-WHEA-Logger']]]",
    ),
    "gpu_driver_reset": (
        "System",
        "*[System[(EventID=4101) and Provider[@Name='Display']]]",
    ),
}


def scan_faults(start: float, end: float, max_events: int = 200) -> list[FaultEvent]:
    """Faults recorded in [start, end]. Returns [] off-Windows or on error."""
    if not IS_WINDOWS:
        return []
    faults: list[FaultEvent] = []
    for kind, (log, xpath) in _QUERIES.items():
        lo = datetime.fromtimestamp(start, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        hi = datetime.fromtimestamp(end + 1, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        combined = (
            f"*[System[TimeCreated[@SystemTime>='{lo}' and @SystemTime<='{hi}']]"
            f" and {xpath[len('*[System['):]}"
        )
        try:
            out = subprocess.run(
                ["wevtutil", "qe", log, f"/q:{combined}", "/f:RenderedXml",
                 "/c", str(max_events), "/rd:true"],
                capture_output=True, text=True, timeout=30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if out.returncode != 0:
            continue
        faults.extend(_parse_events(kind, out.stdout))
    return faults


def _parse_events(kind: str, xml_text: str) -> list[FaultEvent]:
    events: list[FaultEvent] = []
    # wevtutil emits consecutive <Event> documents; wrap them for parsing
    wrapped = f"<root>{xml_text}</root>"
    try:
        root = ET.fromstring(wrapped)
    except ET.ParseError:
        return events
    ns = {"e": "http://schemas.microsoft.com/win/2004/08/events/event"}
    for ev in root.findall("e:Event", ns):
        sys_node = ev.find("e:System", ns)
        if sys_node is None:
            continue
        eid_node = sys_node.find("e:EventID", ns)
        time_node = sys_node.find("e:TimeCreated", ns)
        provider = sys_node.find("e:Provider", ns)
        eid = int(eid_node.get("Name", "0")) if eid_node is not None else 0
        ts = 0.0
        if time_node is not None:
            raw = time_node.get("SystemTime", "")
            try:
                dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                ts = dt.timestamp()
            except ValueError:
                continue
        source = provider.get("Name", "") if provider is not None else ""
        message = _rendered_message(ev, ns)
        events.append(FaultEvent(ts=ts, kind=kind, source=source,
                                 event_id=eid, message=message[:500]))
    return events


def _rendered_message(ev: ET.Element, ns: dict) -> str:
    node = ev.find("e:RenderingInfo/e:Message", ns)
    if node is not None and node.text:
        return " ".join(node.text.split())
    data = []
    for d in ev.findall("e:EventData/e:Data", ns):
        data.append((d.get("Name", ""), d.text or ""))
    return "; ".join(f"{n}={v}" for n, v in data)[:500]


def summarize(faults: list[FaultEvent]) -> str:
    if not faults:
        return "aucun événement anormal"
    parts = []
    by_kind: dict[str, int] = {}
    for f in faults:
        by_kind[f.kind] = by_kind.get(f.kind, 0) + 1
    labels = {"crash": "crash/hang applicatif", "whea": "erreur matérielle WHEA",
              "gpu_driver_reset": "reset du pilote GPU"}
    for kind, count in sorted(by_kind.items()):
        parts.append(f"{count} x {labels.get(kind, kind)}")
    return ", ".join(parts)
