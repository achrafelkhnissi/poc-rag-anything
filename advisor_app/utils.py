import re
from typing import Optional, List, Union, Dict, Any
from config import DEFAULT_RUNTIME
from loguru import logger


INCIDENT_RE = re.compile(r"\bINC\d+\b", flags=re.IGNORECASE)
INCIDENT_RE = re.compile(r"\bINC[\s\-:_]*([0-9]{6,})\b", flags=re.IGNORECASE)
CIValue = Union[Dict[str, Any], str, None]

def extract_incident_id(text: str) -> Optional[str]:
    INCIDENT_RE = re.compile(r"\bINC[\s\-:_]*([0-9]{6,})\b", flags=re.IGNORECASE)
    m = INCIDENT_RE.search(text or "")
    if not m:
        return None
    return "INC" + m.group(1)


def extract_incident_id(text: str) -> Optional[str]:
    INCIDENT_RE = re.compile(r"\bINC\d+\b", flags=re.IGNORECASE)
    m = INCIDENT_RE.search(text or "")
    if not m:
        return None
    return m.group(0).upper()

def heuristic_intent(text: str) -> str:
    t = (text or "").lower()
    for kw in DEFAULT_RUNTIME.resolution_keywords:
        if kw in t:
            return "RESOLUTION"
    return "GENERAL"

def log_timing(state, key: str, ms: float):
    state.timings_ms[key] = ms

def append_log(state, msg: str):
    logger.debug(msg)
    state.logs.append(msg)

def append_log(state, msg: str):
    try:
        pin_id = getattr(getattr(state, "pinned_incident", None), "id", None)
        if pin_id:
            msg = f"[pinned={pin_id}] {msg}"
    except Exception:
        pass
    logger.debug(msg)
    if getattr(state, "logs", None) is None:
        state.logs = []
    state.logs.append(msg)


def format_citations(hits: List[dict]) -> List[dict]:
    out = []
    for h in hits:
        out.append({
            "id": h.get("id"),
            "score": round(float(h.get("score", 0.0)), 4),
            "fields": ["short_description", "description"]
        })
    return out

    from typing import Any, Dict, Optional, Union


def format_ci_line(ci: CIValue, label: str) -> Optional[str]:
    """
    Retourne une ligne prête à être affichée, robuste aux 3 formes:
    - dict normalisé {"name","id","type"}
    - str simple
    - None
    """
    if not ci:
        return None
    if isinstance(ci, str):
        name = ci.strip()
        if not name:
            return None
        return f"**{label}:** {name}"
    # dict
    name = ci.get("name") or ""
    _id  = ci.get("id")
    typ  = ci.get("type")
    if not name and not _id and not typ:
        return None
    line = f"**{label}:** {name or '—'}"
    meta = []
    if typ: meta.append(typ)
    if _id: meta.append(_id)
    if meta:
        line += f" (_{', '.join(meta)}_)"
    return line



