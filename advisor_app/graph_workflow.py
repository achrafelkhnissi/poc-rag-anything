from __future__ import annotations
import time
import datetime
from datetime import timezone
import inspect
from typing import Any, Dict, List
from langgraph.graph import StateGraph, END, START

from models import GraphState, Incident, IncidentHit, Decision
from services import get_incident_by_id, semantic_search_incidents, ask_text
from utils import extract_incident_id, heuristic_intent, append_log, format_ci_line

from prompts import (
    SYSTEM_INTENT_MENU,
    SYSTEM_GENERAL,
    PROMPT_EXPLORE_INCIDENT,
    SYSTEM_EXPLORE_INCIDENT_V2,
    PROMPT_EXPLORE_INCIDENT_V2,
    SYSTEM_RESOLUTION_HIT,
    USER_TEMPLATE_RESOLUTION_HIT,
    SYSTEM_RESOLUTION_FALLBACK,
    USER_TEMPLATE_RESOLUTION_FALLBACK,

)

# ===================== Session Memory (in process) =====================

_DEFAULT_SESSION_KEY = "default"
_MEM: Dict[str, Dict[str, Any]] = {
    _DEFAULT_SESSION_KEY: {
        "last_incident_id": None,
        "last_hits": [],
        "last_mode": None,
        "conversation_history": [],
    }
}

def _mem_get() -> Dict[str, Any]:
    return _MEM[_DEFAULT_SESSION_KEY]

def _mem_update(updates: Dict[str, Any]) -> None:
    store = _mem_get()
    store.update(updates)

def _mem_push(role: str, content: str, max_len: int = 5) -> None:
    store = _mem_get()
    hist: List[Dict[str, str]] = store.get("conversation_history", [])
    hist.append({"role": role, "content": content})
    if len(hist) > max_len:
        hist[:] = hist[-max_len:]
    store["conversation_history"] = hist

# ======================== helpers ========================

async def _maybe_await(x):
    return (await x) if inspect.isawaitable(x) else x

def _now_ms(t0: float) -> float:
    return (time.time() - t0) * 1000.0

def _log(state: GraphState, msg: str) -> None:
    try:
        if state.logs is None:
            state.logs = []
        state.logs.append(msg)
    except Exception:
        pass

def _timing(state: GraphState, name: str, t0: float) -> None:
    try:
        if state.timings_ms is None:
            state.timings_ms = {}
        state.timings_ms[name] = round(_now_ms(t0), 2)
    except Exception:
        pass

def _citations(hits: List[IncidentHit], limit: int = 10) -> List[Dict[str, Any]]:
    out = []
    for h in hits[:limit]:
        hid = getattr(h, "id", getattr(h, "_id", None))
        sc  = getattr(h, "score", getattr(h, "_score", 0.0)) or 0.0
        out.append({"id": str(hid), "score": round(float(sc), 4), "fields": ["short_description", "description"]})
    return out

def _norm_id(x) -> str:
    return (str(x).strip().upper()) if x is not None else ""

def _extract_id(hit) -> str:
    """
    Récupère l'ID/number "métier" depuis un hit (dict ou objet).
    Adapte ici les champs si tu utilises un autre nom (ex: 'incident_id').
    """
    if isinstance(hit, dict):
        return _norm_id(
            hit.get("number")
            or hit.get("id")
            or hit.get("_id")
            or (hit.get("_source", {}) or {}).get("number")
        )
    for attr in ("number", "id", "_id"):
        if hasattr(hit, attr):
            return _norm_id(getattr(hit, attr))
    src = getattr(hit, "source", getattr(hit, "_source", {})) or {}
    return _norm_id(src.get("number"))

def _extract_score(hit) -> float:
    try:
        if isinstance(hit, dict):
            s = hit.get("score", hit.get("_score", 0.0))
        else:
            s = getattr(hit, "score", getattr(hit, "_score", 0.0))
        return float(s or 0.0)
    except Exception:
        return 0.0

def _dedup_hits(hits: List[Any]) -> List[Any]:
    seen = set()
    out = []
    for h in hits or []:
        hid = _extract_id(h)
        if not hid or hid in seen:
            continue
        seen.add(hid)
        out.append(h)
    return out

def _exclude_pinned(hits: List[Any], pinned_id: str | None) -> List[Any]:
    if not pinned_id:
        return hits
    pid = _norm_id(pinned_id)
    return [h for h in (hits or []) if _extract_id(h) != pid]

def _compute_relatives_from_hits(hits: List[Any]) -> tuple[float, float]:
    scores = [_extract_score(h) for h in hits]
    k = min(len(scores), TOPK_FOR_SHARE)
    if k == 0:
        return 0.0, 0.0
    top = scores[:k]
    s1 = top[0]
    s2 = top[1] if k >= 2 else 0.0
    denom = sum(top) or 1e-9
    s1_share = s1 / denom
    margin = (s1 - s2) / (s1 if s1 >= s2 and s1 > 0 else (s2 if s2 > 0 else 1.0))
    if margin < 0:
        margin = 0.0
    return s1_share, margin

def _postprocess_hits(state: GraphState) -> None:
    raw_n = len(state.hits or [])
    state.hits = _dedup_hits(state.hits)

    pinned_id = None
    if getattr(state, "pinned_incident", None):
        pinned_id = getattr(state.pinned_incident, "number", None) or getattr(state.pinned_incident, "id", None)

    state.hits = _exclude_pinned(state.hits, pinned_id)
    final_n = len(state.hits or [])
    append_log(state, f"Retrieve: raw={raw_n}, after dedup/exclude={final_n}, pinned={_norm_id(pinned_id) or 'None'}")

def _fmt_dt_human(val) -> str:
    if not val:
        return ""
    try:
        if isinstance(val, (int, float)):
            dt = datetime.fromtimestamp(int(val), tz=timezone.utc)
        else:
            s = str(val).strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%B %d, %Y")
    except Exception:
        return str(val)

def _get(obj, *keys, default=""):
    if obj is None:
        return default
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and obj[k] not in (None, ""):
                return obj[k]
        src = obj.get("_source") or obj.get("source") or {}
        for k in keys:
            if isinstance(src, dict) and k in src and src[k] not in (None, ""):
                return src[k]
        return default
    for k in keys:
        if hasattr(obj, k):
            v = getattr(obj, k)
            if v not in (None, ""):
                return v
    src = getattr(obj, "_source", getattr(obj, "source", {})) or {}
    if isinstance(src, dict):
        for k in keys:
            if k in src and src[k] not in (None, ""):
                return src[k]
    return default

def _similarity_reason_from_state(state) -> str:
    try:
        ref = state.hits[0] if state.hits else None
        if not ref:
            return "It matches the reported symptoms and context closely."
        ref_sd   = _get(ref, "short_description", default="")
        ref_desc = _get(ref, "description", default="")
        cur = (state.user_query or "").lower()
        reasons = []
        # indices textuels très simples
        if ref_sd:
            reasons.append("short descriptions align")
        if ref_desc and len(ref_desc.split()) > 5:
            reasons.append("detailed description overlaps with the current symptoms")
        if not reasons:
            return "It matches the reported symptoms and context closely."
        if len(reasons) == 1:
            return f"It is top-ranked and the {reasons[0]}."
        return f"It is top-ranked and the {reasons[0]}, and the {reasons[1]}."
    except Exception:
        return "It matches the reported symptoms and context closely."

# route after classify
def _route_menu(state: GraphState) -> str:
    lab = (state.intent or "").upper()
    if lab == "GENERAL":
        return "general"
    return "pinned"

NEAR_DUP_MAX_RANK = 2
USE_RELATIVE_GUARD = True
MIN_S1_SHARE = 0.30
MIN_MARGIN   = 0.15
TOPK_FOR_SHARE = 5

# ============================= Nodes =============================

async def node_load_memory(state: GraphState) -> GraphState:
    t0 = time.time()
    store = _mem_get()
    _log(state, f"[memory] last_incident_id={store.get('last_incident_id')}")
    _timing(state, "load_memory_ms", t0)
    return state

async def node_classify_or_menu(state: GraphState) -> GraphState:
    """GENERAL / RESOLUTION / EXPLORE via LLM; EXPLORE if INCxxxx present."""
    t0 = time.time()
    text = state.user_query or ""
    if extract_incident_id(text):
        state.intent = "EXPLORE"
        _log(state, "intent via regex: EXPLORE")
        _timing(state, "classify_ms", t0)
        append_log(state, f"intent via LLM: {state.intent}")
        return state
    try:
        label = (await _maybe_await(ask_text(text, system=SYSTEM_INTENT_MENU))).strip().upper()
        if label not in ("GENERAL", "RESOLUTION", "EXPLORE"):
            raise ValueError(label)
        state.intent = label
        _log(state, f"intent via LLM: {label}")
    except Exception as e:
        lab = heuristic_intent(text)
        state.intent = "RESOLUTION" if lab == "RESOLUTION" else "GENERAL"
        _log(state, f"intent via heuristic: {state.intent} (LLM error: {e})")

    _timing(state, "classify_ms", t0)
    append_log(state, f"intent via LLM: {state.intent}")
    return state

async def node_general(state: GraphState) -> GraphState:
    t0 = time.time()
    try:
        ans = await _maybe_await(ask_text(state.user_query, system=SYSTEM_GENERAL))
        state.answer = ans
        state.decision = Decision(mode="hit", best_score=1.0)
    except Exception as e:
        state.answer = f"LLM offline. Unable to answer GENERAL question. Error: {e}"
    _timing(state, "general_ms", t0)
    return state

async def node_pinned(state: GraphState) -> GraphState:
    store = _mem_get()
    inc_id = extract_incident_id(state.user_query or "") or store.get("last_incident_id")

    if not inc_id:
        append_log(state, "Pin skipped: no incident id in query and no last_incident_id.")
        state.pinned_incident = None
        return state

    try:
        data = await _maybe_await(get_incident_by_id(inc_id))
    except Exception as e:
        append_log(state, f"Pin error for {inc_id}: {e}")
        state.pinned_incident = None
        store["last_incident_id"] = None
        return state

    if not data or not data.get("id"):
        append_log(state, f"Incident {inc_id} not found. Clearing pinned.")
        state.pinned_incident = None
        store["last_incident_id"] = None
        sugg = (data or {}).get("suggestions")
        if sugg:
            state.answer = (
                f"I couldn't find **{inc_id}**. Did you mean one of: "
                + ", ".join(f"`{s}`" for s in sugg[:5])
            )
        return state

    inc = Incident(**data)
    state.pinned_incident = inc
    store["last_incident_id"] = inc.id
    append_log(state, f"Pinned incident {inc.id}")
    return state

async def node_incident_exploration(state: GraphState) -> GraphState:
    t0 = time.time()
    inc = getattr(state, "pinned_incident", None)

    if not inc:
        state.answer = (
            "I couldn't find a pinned incident for this question. "
            "Please provide an incident number (e.g., `INC12345678`) or pin one first."
        )
        state.decision = Decision(mode="fallback", best_score=0.0)
        _timing(state, "explore_ms", t0)
        append_log(state, "Explore skipped: no pinned incident.")
        return state

    try:
        details = []
        if inc.id or inc.number:
            details.append(f"Incident: {inc.number or inc.id}")
        if inc.short_description:
            details.append(f"Summary: {inc.short_description}")
        if inc.description:
            details.append(f"Details: {inc.description}")
        if inc.priority:
            details.append(f"Priority: {inc.priority}")
        if inc.state_display:
            details.append(f"State: {inc.state_display}")
        if inc.risk:
            details.append(f"Risk: {inc.risk}")

        bs = format_ci_line(inc.business_service, "business_service")
        if bs: details.append(bs)
        ci = format_ci_line(inc.cmdb_ci, "cmdb_ci")
        if ci: details.append(ci)

        if inc.opened_at:
            details.append(f"Opened: {inc.opened_at}")

        incident_text = "\n".join(details)

        user_q = state.user_query or "Tell me about the current incident."
        context_block = f"[INCIDENT]\n{incident_text}"

        prompt = f"{context_block}\n\nUser question:\n{user_q}\n\n{PROMPT_EXPLORE_INCIDENT_V2}"

        ans = await _maybe_await(ask_text(prompt, system=SYSTEM_EXPLORE_INCIDENT_V2))
        state.answer = ans
        state.draft = ans
        state.decision = Decision(mode="hit", best_score=1.0)

        append_log(state, f"Exploration incident: {getattr(inc, 'id', 'unknown')}")

    except Exception as e:
        state.answer = f"LLM offline. Unable to explore incident. Error: {e}"
        state.decision = Decision(mode="hit", best_score=1.0)
        append_log(state, f"Explore error for {getattr(inc, 'id', None)}: {e}")

    _timing(state, "explore_ms", t0)
    return state

async def node_retrieve(state: GraphState) -> GraphState:
    """
    Récupère les incidents similaires via ta recherche sémantique (RRF),
    puis applique le post process (dedup + exclusion du pinned).
    """
    try:
        # 1) Construire les champs de requête selon 'pinned' ou 'question'
        if state.pinned_incident:
            q_short = getattr(state.pinned_incident, "short_description", None) or ""
            q_desc  = getattr(state.pinned_incident, "description", None) or ""
        else:
            # baseline: on réutilise la même question pour short & desc
            q_short = state.user_query or ""
            q_desc  = state.user_query or ""

        # 2) Paramètres (adapte si tu les stockes ailleurs: sidebar UI, state, config)
        top_k = getattr(state, "ui_top_k", 5) or 5
        priorities = getattr(state, "ui_priorities", [1, 2, 3]) or [1, 2, 3]
        states = getattr(state, "ui_states", ["Resolved", "Closed"]) or ["Resolved", "Closed"]

        # 3) Appel service (ta fonction peut être sync ou async; _maybe_await gère les deux)
        hits = await _maybe_await(
            semantic_search_incidents(
                text_short_desc=q_short,
                text_desc=q_desc,
                priorities=priorities,
                states=states,
                limit=top_k
            )
        )

        # 4) Stocker & post process
        state.hits = list(hits or [])
        _postprocess_hits(state)

    except Exception as e:
        # Tolérance pannes: si ES indispo → aucune hit → la décision basculera fallback
        append_log(state, f"Retrieve error (Elastic): {e}")
        state.hits = []

    return state

async def node_decide(state: GraphState) -> GraphState:

    hits = state.hits or []
    if not hits:
        state.decision = Decision(mode="fallback", best_score=0.0)
        append_log(state, "Decision: fallback (no hits after dedup/exclude)")
        return state

    # Rank1 = position du premier après filtrage (ta liste est déjà triée)
    rank1 = 1
    best_score = _extract_score(hits[0])

    mode = "hit" if rank1 <= NEAR_DUP_MAX_RANK else "fallback"

    if mode == "hit" and USE_RELATIVE_GUARD:
        s1_share, margin = _compute_relatives_from_hits(hits)
        guard_ok = (s1_share >= MIN_S1_SHARE) or (margin >= MIN_MARGIN)
        append_log(state, f"Guard check: s1_share={s1_share:.3f}, margin={margin:.3f}, ok={guard_ok}")
        if not guard_ok:
            mode = "fallback"

    state.decision = Decision(mode=mode, best_score=best_score)
    append_log(state, f"Decision: {mode} (rank1={rank1}, s1={best_score:.6f})")
    return state

async def node_draft(state: "GraphState") -> "GraphState":
    decision_mode = getattr(getattr(state, "decision", None), "mode", "fallback") or "fallback"
    current_summary = (state.user_query or "").strip()

    if decision_mode == "hit" and state.hits:
        ref = state.hits[0]  # top-1 similaire (résolu)
        ref_id   = _get(ref, "id", "number", default="")
        ref_sd   = _get(ref, "short_description", default="")
        ref_desc = _get(ref, "description", default="")
        ref_imp  = _get(ref, "impact", "business_service", "cmdb_ci", default="")
        ref_cc   = _get(ref, "close_code", default="")
        ref_cn   = _get(ref, "close_notes", default="")
        ref_res  = _fmt_dt_human(_get(ref, "resolved_at", "close_date", default=""))

        similarity_reason = _similarity_reason_from_state(state)

        user_prompt = USER_TEMPLATE_RESOLUTION_HIT.format(
            current_summary=current_summary,
            similarity_reason=similarity_reason,
            ref_incident_id=ref_id,
            ref_short_description=ref_sd,
            ref_description=ref_desc,
            ref_impact=ref_imp,
            ref_close_code=ref_cc,
            ref_close_notes=ref_cn,
            ref_resolved_at_human=ref_res,
        )

        append_log(state, f"[RES-HIT] using similar incident {ref_id or '(unknown id)'}; reason='{similarity_reason}'")
        try:
            answer = await ask_text(
                user_prompt,
                system=SYSTEM_RESOLUTION_HIT,
                max_tokens=900,
                temperature=0.3,
            )
        except Exception as e:
            append_log(state, f"[RES-HIT] LLM error, falling back: {e}")
            fb_prompt = USER_TEMPLATE_RESOLUTION_FALLBACK.format(current_summary=current_summary)
            answer = await ask_text(
                fb_prompt,
                system=SYSTEM_RESOLUTION_FALLBACK,
                max_tokens=700,
                temperature=0.3,
            )
        state.answer = answer
        state.draft  = answer
        return state

    # --- FALLBACK (pas de hit ou décision fallback)
    fb_prompt = USER_TEMPLATE_RESOLUTION_FALLBACK.format(current_summary=current_summary)
    append_log(state, "[RES-FB] no acceptable similar incident → using fallback playbook")
    try:
        answer = await ask_text(
            fb_prompt,
            system=SYSTEM_RESOLUTION_FALLBACK,
            max_tokens=700,
            temperature=0.3,
        )
    except Exception as e:
        append_log(state, f"[RES-FB] LLM error: {e}")
        answer = (
            "We could not reach the LLM right now. Please retry, or share logs/metrics to proceed with a manual checklist."
        )
    state.answer = answer
    state.draft  = answer
    return state

async def node_format(state: GraphState) -> GraphState:
    t0 = time.time()
    cits = _citations(state.hits or [], limit=10) if state.hits else []
    state.citations = cits

    header = "### Remediation Answer (mode: {m})\n".format(
        m=state.decision.mode if state.decision else "fallback",
        s=state.decision.best_score if state.decision else 0.0
    )
    body = (state.answer or  state.draft or "No draft available.")
    state.answer = header + body
    _timing(state, "format_ms", t0)
    append_log(state, "Formatted final answer")
    return state

async def node_update_memory(state: GraphState) -> GraphState:
    t0 = time.time()
    # keep last incident id
    lid = state.pinned_incident.id if state.pinned_incident and state.pinned_incident.id else _mem_get().get("last_incident_id")

    # store hits as dicts
    dumped = []
    for h in state.hits or []:
        try:
            dumped.append(h.model_dump())
        except Exception:
            hid = getattr(h, "id", getattr(h, "_id", None))
            sc  = getattr(h, "score", getattr(h, "_score", 0.0))
            src = getattr(h, "source", getattr(h, "_source", {})) or {}
            dumped.append({"_id": hid, "_score": sc, "_source": src})

    _mem_update({
        "last_incident_id": lid,
        "last_hits": dumped or _mem_get().get("last_hits", []),
        "last_mode": (state.intent or (state.decision.mode if state.decision else None)),
    })

    if state.user_query:
        _mem_push("user", state.user_query, max_len=5)
    if state.answer:
        _mem_push("assistant", state.answer, max_len=5)

    _log(state, "[memory] updated")
    _timing(state, "update_memory_ms", t0)
    return state

# ============================ Build graph ============================

def build_graph():
    g = StateGraph(GraphState)

    # Nodes
    g.add_node("load_memory", node_load_memory)
    g.add_node("classify_or_menu", node_classify_or_menu)
    g.add_node("general", node_general)
    g.add_node("pinned", node_pinned)
    g.add_node("incident_exploration", node_incident_exploration)
    g.add_node("retrieve", node_retrieve)
    g.add_node("decide", node_decide)
    g.add_node("draft", node_draft)
    g.add_node("format", node_format)
    g.add_node("update_memory", node_update_memory)

    # Edges
    g.add_edge(START, "load_memory")
    g.add_edge("load_memory", "classify_or_menu")

    g.add_conditional_edges("classify_or_menu", _route_menu, {
        "general": "general",
        "pinned": "pinned",
    })

    # GENERAL branch
    g.add_edge("general", "update_memory")
    g.add_edge("update_memory", END)

    # After pinned: EXPLORE vs RESOLUTION
    def _route_after_pinned(state: GraphState) -> str:
        return "incident_exploration" if (state.intent or "").upper() == "EXPLORE" else "retrieve"

    g.add_conditional_edges("pinned", _route_after_pinned, {
        "incident_exploration": "incident_exploration",
        "retrieve": "retrieve",
    })

    # EXPLORE branch
    g.add_edge("incident_exploration", "update_memory")

    # RESOLUTION branch
    g.add_edge("retrieve", "decide")
    g.add_edge("decide", "draft")
    g.add_edge("draft", "format")
    g.add_edge("format", "update_memory")

    return g.compile()
