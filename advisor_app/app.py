import streamlit as st
import asyncio
import os
from dotenv import load_dotenv
from models import GraphState
from graph_workflow import build_graph
from utils import extract_incident_id

# Load environment variables from .env file
load_dotenv()

st.set_page_config(page_title="Demo", page_icon="🧭", layout="wide")

# -------------------------------------------------
# 0) Init session (history + graph + defaults)
# -------------------------------------------------
if "history" not in st.session_state:
    st.session_state.history = []  # [{"role": "user"|"assistant", "content": str, "debug": dict?}]
if "graph" not in st.session_state:
    st.session_state.graph = build_graph()

# Valeurs par défaut pour le sidebar (persistantes)
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "Meta-llama-3.3-70B-Instruct")
if "ui_model" not in st.session_state:
    st.session_state.ui_model = DEFAULT_MODEL
if "ui_temperature" not in st.session_state:
    st.session_state.ui_temperature = 0.3
if "ui_priorities_txt" not in st.session_state:
    st.session_state.ui_priorities_txt = "1,2,3"
if "ui_states" not in st.session_state:
    st.session_state.ui_states = ["Closed", "Resolved"]
if "ui_debug" not in st.session_state:
    st.session_state.ui_debug = False

# -------------------------------------------------
# 1) Sidebar controls (modèle, température, filtres, debug)
# -------------------------------------------------
with st.sidebar:

    # ---- Model ----
    st.markdown("### Model")
    st.selectbox(
        "LLM model",
        ["Meta-llama-3.3-70B-Instruct", "meta-llama-4-Scout-17B-16E-Instruct","openai-gpt-oss-20b" ],
        key="ui_model"
    )
    st.slider(
        "Temperature",
        0.0, 1., 0.3 or st.session_state.ui_temperature,
        key="ui_temperature",
        help="Tip: keep 0.2–0.5 for production answers."
    )

    # ---- Search filters ----
    st.markdown("### Search filters")
    st.text_input("Priorities (comma separated)", "1,2,3", key="ui_priorities")
    st.multiselect(
        "States",
        ["Closed", "Resolved"],
        default=["Closed", "Resolved"],
        key="ui_states"
    )

    st.markdown("---")
    st.markdown("### Tools")
    st.checkbox("Debug mode", key="debug")

def _parse_priorities(txt: str):
    try:
        return [int(x.strip()) for x in (txt or "").split(",") if x.strip().isdigit()]
    except Exception:
        return [1, 2, 3]

def run_once(user_query: str):
    # Prépare l’état à envoyer au graph
    prios = _parse_priorities(st.session_state.ui_priorities_txt)
    states = st.session_state.ui_states
    os.environ["OPENAI_MODEL"] = st.session_state.ui_model
    os.environ["OPENAI_TEMPERATURE"] = str(st.session_state.ui_temperature)
    st.session_state.current_model = st.session_state.ui_model
    st.session_state.current_temperature = st.session_state.ui_temperature

    state = GraphState(
        user_query=user_query,
        ui_priorities=prios,
        ui_states=states,
    )

    graph = st.session_state.graph
    result = asyncio.run(graph.ainvoke(state))

    if isinstance(result, dict):
        result = GraphState(**result)

    pinned_dump = result.pinned_incident.model_dump() if result.pinned_incident else None
    dbg = {
        "mode": (result.decision.mode if result.decision else "fallback"),
        "best_score": (result.decision.best_score if result.decision else 0.0),
        "pinned": pinned_dump,
        "hits": [h.model_dump() for h in (result.hits or [])],
        "timings_ms": result.timings_ms,
        "logs": result.logs,
        "state": state
    }

    content = result.answer or "[no answer]"
    return content, dbg


st.title("PoC Remediation")

for m in st.session_state.history:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if st.session_state.get("debug") and m.get("debug") is not None:
            with st.expander("Debug", expanded=False):
                st.json(m["debug"])

user_query = st.chat_input("Ask me anything about incidents or general IT questions…")
if user_query:
    # 1) push le message user
    st.session_state.history.append({"role": "user", "content": user_query})
    with st.chat_message("user"):
        st.markdown(user_query)

    # 2) exécute le graphe
    content, dbg = run_once(user_query)

    # 3) affiche et pousse le message assistant
    with st.chat_message("assistant"):
        st.markdown(content)
        if st.session_state.get("debug") and dbg is not None:
            with st.expander("Debug", expanded=False):
                st.json(dbg)

    assistant_msg = {"role": "assistant", "content": content}
    if st.session_state.get("debug") and dbg is not None:
        assistant_msg["debug"] = dbg
    st.session_state.history.append(assistant_msg)
