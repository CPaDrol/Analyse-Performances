"""Optional LLM synthesis via the Mistral API. Stdlib HTTP only (no SDK)."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

API_URL = "https://api.mistral.ai/v1/chat/completions"

SYSTEM_PROMPT = (
    "Tu es un expert en optimisation de PC de jeu. On te donne des métriques "
    "collectées pendant des sessions de jeu sur un PC Windows avec GPU NVIDIA, "
    "ainsi que les constats d'un moteur de règles. Rédige une synthèse courte en "
    "français (10 lignes max) : 1) un diagnostic global clair, 2) les 3 actions "
    "prioritaires les plus utiles, concrètes et adaptées aux métriques. Ne répète "
    "pas tous les chiffres. Ne promets pas de gains chiffrés."
)


def llm_available(api_key: str) -> bool:
    return bool(api_key)


def synthesize(stats_payload: dict, findings: list[dict], api_key: str,
               model: str = "mistral-small-latest", timeout: int = 60) -> str | None:
    """Return the LLM synthesis text, or None on any failure (never raises)."""
    if not api_key:
        return None
    user_content = {
        "metriques": stats_payload,
        "constats": findings,
    }
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(user_content, ensure_ascii=False)},
        ],
        "temperature": 0.3,
        "max_tokens": 500,
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError,
            json.JSONDecodeError, OSError, TimeoutError):
        return None
