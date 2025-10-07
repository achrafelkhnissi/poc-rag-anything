# Graph Workflow Comprehensive Guide

## Table of Contents
1. [Executive Summary](#executive-summary)
2. [High-Level Architecture](#high-level-architecture)
3. [System Components](#system-components)
4. [Detailed Flow Analysis](#detailed-flow-analysis)
5. [Node-by-Node Deep Dive](#node-by-node-deep-dive)
6. [Data Structures](#data-structures)
7. [Memory Management](#memory-management)
8. [Helper Functions](#helper-functions)
9. [Configuration & Constants](#configuration--constants)
10. [Error Handling Strategy](#error-handling-strategy)
11. [Performance Considerations](#performance-considerations)
12. [Deployment & Integration](#deployment--integration)

---

## Executive Summary

The `graph_workflow.py` file implements an **intelligent incident management and resolution system** using **LangGraph** (a graph-based workflow orchestration framework). This system acts as an AI-powered IT assistant that can:

- **Classify user intents** (General IT questions, Resolution requests, Incident exploration)
- **Retrieve similar resolved incidents** using semantic search via Elasticsearch
- **Generate contextual remediation advice** using LLMs (Large Language Models)
- **Manage session memory** for conversation continuity
- **Provide citations and reasoning** for transparency

### Key Value Propositions
- **Intelligent Routing**: Automatically determines what type of help the user needs
- **RAG-based Resolution**: Leverages historical incident data to provide proven solutions
- **Context Awareness**: Maintains conversation state and incident pinning
- **Fallback Mechanisms**: Gracefully handles errors and missing data
- **Professional Output**: Structured responses with citations and confidence scoring

---

## High-Level Architecture

```mermaid
graph TB
    subgraph "External Systems"
        ES[Elasticsearch<br/>Incident Index]
        LLM[OpenAI LLMs<br/>GPT Models]
        UI[Streamlit UI<br/>User Interface]
    end

    subgraph "Graph Workflow Engine"
        GW[graph_workflow.py<br/>LangGraph StateGraph]

        subgraph "Core Nodes"
            LM[Load Memory]
            CL[Classify Intent]
            GE[General Handler]
            PI[Pin Incident]
            EX[Explore Incident]
            RE[Retrieve Similar]
            DE[Decide Strategy]
            DR[Draft Response]
            FO[Format Output]
            UM[Update Memory]
        end
    end

    subgraph "Supporting Modules"
        MO[models.py<br/>Data Structures]
        SE[services.py<br/>External APIs]
        UT[utils.py<br/>Helper Functions]
        PR[prompts.py<br/>LLM Templates]
    end

    UI --> GW
    GW --> ES
    GW --> LLM
    GW --> MO
    GW --> SE
    GW --> UT
    GW --> PR

    LM --> CL
    CL --> GE
    CL --> PI
    PI --> EX
    PI --> RE
    RE --> DE
    DE --> DR
    DR --> FO
    FO --> UM
    GE --> UM
    EX --> UM
    UM --> UI
```

### Architectural Patterns Used

1. **State Machine Pattern**: LangGraph manages state transitions
2. **Strategy Pattern**: Different handlers for different intents
3. **Chain of Responsibility**: Sequential processing with conditional routing
4. **Repository Pattern**: Elasticsearch as data layer abstraction
5. **Template Method**: LLM prompt templating system
6. **Singleton Pattern**: Global memory management
7. **Observer Pattern**: Logging and timing instrumentation

---

## System Components

### Core Technologies Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Workflow Engine** | LangGraph | State management and flow orchestration |
| **Vector Search** | Elasticsearch | Semantic similarity search for incidents |
| **LLM Interface** | OpenAI API | Natural language processing and generation |
| **Data Validation** | Pydantic | Type safety and data modeling |
| **Memory Store** | In-process Dict | Session state persistence |
| **UI Framework** | Streamlit | User interface (external) |

### Data Flow Architecture

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Streamlit UI
    participant GW as Graph Workflow
    participant MEM as Memory Store
    participant ES as Elasticsearch
    participant LLM as OpenAI

    U->>UI: Submit Query
    UI->>GW: Initialize GraphState
    GW->>MEM: Load Session Memory
    GW->>LLM: Classify Intent

    alt Intent: GENERAL
        GW->>LLM: Generate General Answer
    else Intent: RESOLUTION
        GW->>ES: Retrieve Similar Incidents
        GW->>GW: Apply Decision Logic
        GW->>LLM: Generate Resolution
    else Intent: EXPLORE
        GW->>ES: Fetch Specific Incident
        GW->>LLM: Generate Exploration
    end

    GW->>MEM: Update Session State
    GW->>UI: Return Formatted Response
    UI->>U: Display Result
```

---

## Detailed Flow Analysis

### Primary Execution Paths

The system follows three main execution paths based on user intent:

```mermaid
flowchart TD
    START([User Query]) --> LOAD[Load Memory]
    LOAD --> CLASSIFY{Classify Intent}

    CLASSIFY -->|GENERAL| GEN[General Handler]
    CLASSIFY -->|RESOLUTION/EXPLORE| PIN[Pin Incident]

    PIN --> ROUTE{Route by Intent}
    ROUTE -->|EXPLORE| EXPLORE[Incident Exploration]
    ROUTE -->|RESOLUTION| RETRIEVE[Retrieve Similar]

    RETRIEVE --> DECIDE{Decision Logic}
    DECIDE -->|HIT| DRAFT_HIT[Draft with Similar]
    DECIDE -->|FALLBACK| DRAFT_FB[Draft Fallback]

    GEN --> UPDATE[Update Memory]
    EXPLORE --> UPDATE
    DRAFT_HIT --> FORMAT[Format Output]
    DRAFT_FB --> FORMAT
    FORMAT --> UPDATE
    UPDATE --> END([Return Response])

    style START fill:#e1f5fe
    style END fill:#e8f5e8
    style CLASSIFY fill:#fff3e0
    style ROUTE fill:#fff3e0
    style DECIDE fill:#fff3e0
```

### Decision Points & Logic

#### 1. Intent Classification
```python
# Logic Flow:
if extract_incident_id(query):
    intent = "EXPLORE"
elif llm_classification in ["GENERAL", "RESOLUTION", "EXPLORE"]:
    intent = llm_classification
else:
    intent = heuristic_intent(query) or "GENERAL"
```

#### 2. Resolution Strategy Decision
```python
# Decision Matrix:
if no_similar_incidents:
    mode = "fallback"
elif rank1_score > threshold AND (high_confidence OR significant_margin):
    mode = "hit"  # Use similar incident
else:
    mode = "fallback"  # Use generic playbook
```

---

## Node-by-Node Deep Dive

### 1. `node_load_memory`
**Purpose**: Initialize session context and load conversation history

```python
async def node_load_memory(state: GraphState) -> GraphState:
    t0 = time.time()
    store = _mem_get()  # Get global memory store
    _log(state, f"[memory] last_incident_id={store.get('last_incident_id')}")
    _timing(state, "load_memory_ms", t0)
    return state
```

**Key Responsibilities**:
- Retrieve session-specific memory store
- Load last incident ID for context continuity
- Initialize timing measurements
- Set up logging context

**Memory Structure**:
```python
{
    "last_incident_id": "INC12345678",
    "last_hits": [...],  # Previous search results
    "last_mode": "hit",  # Previous decision mode
    "conversation_history": [
        {"role": "user", "content": "..."},
        {"role": "assistant", "content": "..."}
    ]
}
```

### 2. `node_classify_or_menu`
**Purpose**: Intelligent intent classification using LLM + heuristics

```mermaid
flowchart TD
    INPUT[User Query] --> REGEX{Contains INCxxxxx?}
    REGEX -->|Yes| EXPLORE[Intent: EXPLORE]
    REGEX -->|No| LLM[LLM Classification]

    LLM --> VALID{Valid Response?}
    VALID -->|Yes| INTENT[Set Intent]
    VALID -->|No| HEURISTIC[Heuristic Fallback]

    HEURISTIC --> FINAL[Final Intent]
    INTENT --> FINAL
    EXPLORE --> FINAL
```

**Classification Logic**:
1. **Regex Detection**: If query contains incident ID pattern (INCxxxxxxxx) → EXPLORE
2. **LLM Classification**: Send to OpenAI with classification prompt
3. **Heuristic Fallback**: If LLM fails, use keyword-based heuristics
4. **Default Handling**: Default to GENERAL if all methods fail

**LLM Prompt System**:
```python
SYSTEM_INTENT_MENU = (
    "You are an intent router. Read the user's message and return EXACTLY ONE label:\n"
    " - GENERAL (explanatory IT Q&A: definitions, how it works)\n"
    " - RESOLUTION (user asks for help to troubleshoot/resolve an issue)\n"
    " - EXPLORE (user wants to explore a specific incident: details, impact, history, similar, resolution)\n"
    "Reply with ONLY the label: GENERAL, RESOLUTION, or EXPLORE."
)
```

### 3. `node_general`
**Purpose**: Handle general IT knowledge questions

```python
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
```

**Characteristics**:
- **Direct LLM Query**: No incident retrieval needed
- **Educational Focus**: Definitions, explanations, how-to guides
- **High Confidence**: Always sets best_score=1.0
- **Error Resilience**: Graceful degradation if LLM unavailable

### 4. `node_pinned`
**Purpose**: Retrieve and pin specific incident for context

```mermaid
flowchart TD
    START[Check for Incident ID] --> EXTRACT{Extract ID}
    EXTRACT -->|Found in Query| FETCH[Fetch from ES]
    EXTRACT -->|Not Found| MEMORY{Check Memory}
    MEMORY -->|Has Last ID| FETCH
    MEMORY -->|No Last ID| SKIP[Skip Pinning]

    FETCH --> EXISTS{Incident Exists?}
    EXISTS -->|Yes| PIN[Pin Incident]
    EXISTS -->|No| SUGGEST[Show Suggestions]

    PIN --> UPDATE_MEM[Update Memory]
    SUGGEST --> CLEAR_MEM[Clear Memory]
    SKIP --> END[Continue]
    UPDATE_MEM --> END
    CLEAR_MEM --> END
```

**Error Handling**:
- **Not Found**: Shows suggested similar incident IDs
- **API Error**: Clears pinned state and logs error
- **Memory Cleanup**: Removes invalid incident IDs from session

### 5. `node_incident_exploration`
**Purpose**: Deep-dive analysis of a specific incident

**Data Compilation Process**:
```python
details = []
if inc.id or inc.number:
    details.append(f"Incident: {inc.number or inc.id}")
if inc.short_description:
    details.append(f"Summary: {inc.short_description}")
# ... additional fields

incident_text = "\n".join(details)
context_block = f"[INCIDENT]\n{incident_text}"
prompt = f"{context_block}\n\nUser question:\n{user_q}\n\n{PROMPT_EXPLORE_INCIDENT_V2}"
```

**LLM Context Structure**:
- **Incident Metadata**: ID, priority, state, risk level
- **Descriptive Content**: Short and long descriptions
- **Business Context**: Affected services, CI items
- **Temporal Data**: Open date, resolution timeline
- **User Question**: Specific exploration request

### 6. `node_retrieve`
**Purpose**: Semantic search for similar resolved incidents

```mermaid
flowchart TD
    INPUT[Query/Incident] --> BUILD{Build Search Query}
    BUILD -->|Pinned Incident| USE_INC[Use Incident Fields]
    BUILD -->|User Query| USE_QUERY[Use Query Text]

    USE_INC --> SEARCH[Elasticsearch Search]
    USE_QUERY --> SEARCH

    SEARCH --> POST[Post-process Results]
    POST --> DEDUP[Remove Duplicates]
    DEDUP --> EXCLUDE[Exclude Pinned]
    EXCLUDE --> FILTER[Apply Filters]
    FILTER --> STORE[Store in State]
```

**Search Strategy**:
1. **Query Construction**:
   - If incident pinned: Use its short_description + description
   - If no incident: Use user query for both fields
2. **Elasticsearch RRF**: Reciprocal Rank Fusion for better relevance
3. **Filtering**: Priority levels, incident states (Resolved/Closed)
4. **Post-processing**: Deduplication and exclusion logic

**Parameters**:
```python
top_k = getattr(state, "ui_top_k", 5) or 5
priorities = getattr(state, "ui_priorities", [1, 2, 3]) or [1, 2, 3]
states = getattr(state, "ui_states", ["Resolved", "Closed"]) or ["Resolved", "Closed"]
```

### 7. `node_decide`
**Purpose**: Determine resolution strategy based on search quality

```mermaid
flowchart TD
    HITS{Has Search Results?} -->|No| FALLBACK[Mode: Fallback]
    HITS -->|Yes| RANK[Check Rank Position]

    RANK --> GUARD{Quality Guard Check}
    GUARD -->|Pass| HIT[Mode: Hit]
    GUARD -->|Fail| FALLBACK

    subgraph "Quality Metrics"
        S1[Top Score Share]
        MARGIN[Score Margin]
        THRESHOLD[Min Thresholds]
    end
```

**Decision Algorithm**:
```python
# Constants
NEAR_DUP_MAX_RANK = 2
MIN_S1_SHARE = 0.30  # Top result must have 30%+ of total score
MIN_MARGIN = 0.15    # 15%+ margin between top 2 results

# Logic
if no_hits:
    mode = "fallback"
elif rank1 > NEAR_DUP_MAX_RANK:
    mode = "fallback"
elif USE_RELATIVE_GUARD and not quality_check:
    mode = "fallback"
else:
    mode = "hit"
```

**Quality Guard Metrics**:
- **Score Share**: Top result's percentage of total score mass
- **Score Margin**: Relative difference between #1 and #2 results
- **Confidence Threshold**: Ensures high-quality matches only

### 8. `node_draft`
**Purpose**: Generate resolution advice using appropriate strategy

```mermaid
flowchart TD
    MODE{Decision Mode} -->|HIT| SIMILAR[Use Similar Incident]
    MODE -->|FALLBACK| GENERIC[Use Generic Playbook]

    SIMILAR --> EXTRACT[Extract Reference Data]
    EXTRACT --> TEMPLATE[Apply HIT Template]
    TEMPLATE --> LLM_HIT[Generate with Context]
    LLM_HIT --> ERROR_HIT{LLM Success?}
    ERROR_HIT -->|No| FALLBACK_RESCUE[Fallback Rescue]
    ERROR_HIT -->|Yes| STORE[Store Answer]

    GENERIC --> TEMPLATE_FB[Apply Fallback Template]
    TEMPLATE_FB --> LLM_FB[Generate Generic]
    LLM_FB --> ERROR_FB{LLM Success?}
    ERROR_FB -->|No| MANUAL[Manual Checklist]
    ERROR_FB -->|Yes| STORE

    FALLBACK_RESCUE --> STORE
    MANUAL --> STORE
```

**Template System**:

**HIT Template Structure**:
```python
USER_TEMPLATE_RESOLUTION_HIT = """
Current Issue: {current_summary}

I found a similar resolved incident ({ref_incident_id}) that {similarity_reason}

Reference Incident Details:
- Summary: {ref_short_description}
- Description: {ref_description}
- Business Impact: {ref_impact}
- Resolution: {ref_close_code}
- Resolution Notes: {ref_close_notes}
- Resolved Date: {ref_resolved_at_human}

Based on this similar incident, provide specific resolution steps...
"""
```

**Reference Data Extraction**:
```python
ref_id   = _get(ref, "id", "number", default="")
ref_sd   = _get(ref, "short_description", default="")
ref_desc = _get(ref, "description", default="")
ref_imp  = _get(ref, "impact", "business_service", "cmdb_ci", default="")
ref_cc   = _get(ref, "close_code", default="")
ref_cn   = _get(ref, "close_notes", default="")
ref_res  = _fmt_dt_human(_get(ref, "resolved_at", "close_date", default=""))
```

### 9. `node_format`
**Purpose**: Structure final output with metadata and citations

```python
async def node_format(state: GraphState) -> GraphState:
    t0 = time.time()
    cits = _citations(state.hits or [], limit=10) if state.hits else []
    state.citations = cits

    header = "### Remediation Answer (mode: {m})\n".format(
        m=state.decision.mode if state.decision else "fallback"
    )
    body = (state.answer or state.draft or "No draft available.")
    state.answer = header + body
    _timing(state, "format_ms", t0)
    return state
```

**Citation Format**:
```python
{
    "id": "INC12345678",
    "score": 0.8547,
    "fields": ["short_description", "description"]
}
```

### 10. `node_update_memory`
**Purpose**: Persist session state and conversation history

**Memory Updates**:
```python
_mem_update({
    "last_incident_id": lid,
    "last_hits": dumped_hits,  # Serialized search results
    "last_mode": state.intent or state.decision.mode,
})

# Conversation history (rolling window)
if state.user_query:
    _mem_push("user", state.user_query, max_len=5)
if state.answer:
    _mem_push("assistant", state.answer, max_len=5)
```

---

## Data Structures

### GraphState: The Central State Object

```python
class GraphState(BaseModel):
    # Input
    user_query: str                    # Original user question
    incident_id: Optional[str] = None  # Extracted incident ID

    # UI Parameters
    ui_top_k: int = 5                  # Number of results to retrieve
    ui_min_score: float = 0.30         # Minimum relevance score
    ui_priorities: List[int] = []      # Filter: priority levels
    ui_states: List[str] = []          # Filter: incident states

    # Processing State
    intent: Optional[Intent] = None     # GENERAL/RESOLUTION/EXPLORE
    pinned_incident: Optional[Incident] = None  # Current incident context
    hits: List[IncidentHit] = []       # Search results
    decision: Optional[Decision] = None # Resolution strategy

    # Output
    draft: Optional[str] = None        # Intermediate response
    answer: Optional[str] = None       # Final formatted response
    citations: List[Dict[str, Any]] = [] # Source references

    # Instrumentation
    timings_ms: Dict[str, float] = {}  # Performance metrics
    logs: List[str] = []               # Debug information
```

### Incident: Business Entity Model

```python
class Incident(BaseModel):
    id: Optional[str] = None              # Unique identifier
    number: Optional[str] = None          # Business-friendly ID (INCxxxxxxxx)
    short_description: Optional[str] = None  # Brief summary
    description: Optional[str] = None     # Detailed description

    # Operational Fields
    priority: Optional[str] = None        # 1-Critical, 2-High, 3-Medium, 4-Low
    state_display: Optional[str] = None   # New/In Progress/Resolved/Closed
    risk: Optional[str] = None           # Risk assessment

    # Business Context
    cmdb_ci: Optional[Any] = None        # Configuration Item
    business_service: Optional[Any] = None # Affected service
    u_environment: Optional[str] = None   # Environment (Prod/Dev/Test)

    # Temporal
    opened_at: Optional[str] = None       # Creation timestamp
```

### IncidentHit: Search Result Wrapper

```python
class IncidentHit(BaseModel):
    id: str = Field(alias="_id")          # Elasticsearch document ID
    score: float = Field(alias="_score")  # Relevance score (0.0-1.0)
    source: Dict[str, Any] = Field(alias="_source")  # Full document
```

### Decision: Strategy Selection

```python
class Decision(BaseModel):
    mode: Mode                # "hit" or "fallback"
    best_score: float         # Confidence score
```

---

## Memory Management

### Session Memory Architecture

```mermaid
graph TD
    subgraph "Global Memory Store"
        DEFAULT[default session]
        SESSION1[session_1]
        SESSION2[session_2]
    end

    subgraph "Session Data Structure"
        LAST_INC[last_incident_id]
        LAST_HITS[last_hits[]]
        LAST_MODE[last_mode]
        CONV_HIST[conversation_history[]]
    end

    DEFAULT --> LAST_INC
    DEFAULT --> LAST_HITS
    DEFAULT --> LAST_MODE
    DEFAULT --> CONV_HIST
```

**Memory Operations**:

```python
# Memory Access
def _mem_get() -> Dict[str, Any]:
    return _MEM[_DEFAULT_SESSION_KEY]

# Memory Updates
def _mem_update(updates: Dict[str, Any]) -> None:
    store = _mem_get()
    store.update(updates)

# Conversation History (Rolling Window)
def _mem_push(role: str, content: str, max_len: int = 5) -> None:
    store = _mem_get()
    hist = store.get("conversation_history", [])
    hist.append({"role": role, "content": content})
    if len(hist) > max_len:
        hist[:] = hist[-max_len:]  # Keep last N entries
    store["conversation_history"] = hist
```

**Memory Persistence Strategy**:
- **In-Process**: Current implementation uses global dictionary
- **Production Considerations**: Should use Redis, Database, or Session Store
- **Session Isolation**: Each user/session should have separate memory space
- **Cleanup**: Implement TTL and memory limits for production

---

## Helper Functions

### Data Extraction Utilities

```python
def _extract_id(hit) -> str:
    """Extract business ID from Elasticsearch hit object"""
    if isinstance(hit, dict):
        return _norm_id(
            hit.get("number") or hit.get("id") or hit.get("_id") or
            (hit.get("_source", {}) or {}).get("number")
        )
    # Handle object attributes
    for attr in ("number", "id", "_id"):
        if hasattr(hit, attr):
            return _norm_id(getattr(hit, attr))
    return ""

def _extract_score(hit) -> float:
    """Extract relevance score from search result"""
    try:
        if isinstance(hit, dict):
            return float(hit.get("score", hit.get("_score", 0.0)) or 0.0)
        else:
            return float(getattr(hit, "score", getattr(hit, "_score", 0.0)) or 0.0)
    except Exception:
        return 0.0
```

### Data Processing Pipeline

```python
def _postprocess_hits(state: GraphState) -> None:
    """Complete post-processing pipeline for search results"""
    raw_n = len(state.hits or [])

    # Step 1: Remove duplicates
    state.hits = _dedup_hits(state.hits)

    # Step 2: Exclude pinned incident from results
    pinned_id = None
    if getattr(state, "pinned_incident", None):
        pinned_id = (getattr(state.pinned_incident, "number", None) or
                    getattr(state.pinned_incident, "id", None))
    state.hits = _exclude_pinned(state.hits, pinned_id)

    final_n = len(state.hits or [])
    append_log(state, f"Retrieve: raw={raw_n}, after dedup/exclude={final_n}")
```

### Quality Assessment Functions

```python
def _compute_relatives_from_hits(hits: List[Any]) -> tuple[float, float]:
    """Calculate relative quality metrics for decision making"""
    scores = [_extract_score(h) for h in hits]
    k = min(len(scores), TOPK_FOR_SHARE)  # Top-K for share calculation

    if k == 0:
        return 0.0, 0.0

    top = scores[:k]
    s1 = top[0]  # Best score
    s2 = top[1] if k >= 2 else 0.0  # Second best

    # Score share: How much of total score mass does #1 have?
    denom = sum(top) or 1e-9
    s1_share = s1 / denom

    # Score margin: Relative difference between #1 and #2
    margin = (s1 - s2) / (s1 if s1 >= s2 and s1 > 0 else (s2 if s2 > 0 else 1.0))
    margin = max(0.0, margin)  # Ensure non-negative

    return s1_share, margin
```

### Date/Time Formatting

```python
def _fmt_dt_human(val) -> str:
    """Convert various datetime formats to human-readable string"""
    if not val:
        return ""
    try:
        if isinstance(val, (int, float)):
            # Unix timestamp
            dt = datetime.fromtimestamp(int(val), tz=timezone.utc)
        else:
            # ISO string
            s = str(val).strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%B %d, %Y")
    except Exception:
        return str(val)  # Fallback to string representation
```

---

## Configuration & Constants

### Decision Parameters

```python
# Quality thresholds for hit/fallback decision
NEAR_DUP_MAX_RANK = 2      # Maximum rank for "hit" mode
USE_RELATIVE_GUARD = True   # Enable quality guard checks
MIN_S1_SHARE = 0.30        # Minimum top score share (30%)
MIN_MARGIN = 0.15          # Minimum score margin (15%)
TOPK_FOR_SHARE = 5         # Number of results for share calculation
```

**Tuning Guidelines**:
- **NEAR_DUP_MAX_RANK**: Lower = stricter (only top results), Higher = more lenient
- **MIN_S1_SHARE**: Higher = top result must dominate more strongly
- **MIN_MARGIN**: Higher = requires clearer separation between top results
- **TOPK_FOR_SHARE**: More results = more stable share calculation

### Memory Configuration

```python
_DEFAULT_SESSION_KEY = "default"
_MEM: Dict[str, Dict[str, Any]] = {
    _DEFAULT_SESSION_KEY: {
        "last_incident_id": None,
        "last_hits": [],
        "last_mode": None,
        "conversation_history": [],
    }
}
```

---

## Error Handling Strategy

### Multi-Layer Error Resilience

```mermaid
flowchart TD
    SERVICE[External Service Call] --> ERROR{Error Occurs?}
    ERROR -->|No| SUCCESS[Continue Normal Flow]
    ERROR -->|Yes| CATCH[Exception Handling]

    CATCH --> TYPE{Error Type}
    TYPE -->|Network| RETRY[Retry Logic]
    TYPE -->|API| FALLBACK[Fallback Mode]
    TYPE -->|Data| DEFAULT[Default Values]

    RETRY --> LIMIT{Retry Limit?}
    LIMIT -->|Not Reached| SERVICE
    LIMIT -->|Exceeded| FALLBACK

    FALLBACK --> LOG[Log Error]
    DEFAULT --> LOG
    SUCCESS --> LOG
    LOG --> CONTINUE[Continue Processing]
```

### Error Categories & Responses

#### 1. LLM API Errors
```python
try:
    answer = await ask_text(prompt, system=SYSTEM_RESOLUTION_HIT)
except Exception as e:
    append_log(state, f"[RES-HIT] LLM error, falling back: {e}")
    # Graceful degradation to fallback template
    fb_prompt = USER_TEMPLATE_RESOLUTION_FALLBACK.format(current_summary=current_summary)
    answer = await ask_text(fb_prompt, system=SYSTEM_RESOLUTION_FALLBACK)
```

#### 2. Elasticsearch Errors
```python
try:
    hits = await semantic_search_incidents(...)
except Exception as e:
    append_log(state, f"Retrieve error (Elastic): {e}")
    state.hits = []  # Empty results trigger fallback mode
```

#### 3. Data Validation Errors
```python
try:
    inc = Incident(**data)  # Pydantic validation
    state.pinned_incident = inc
except Exception as e:
    append_log(state, f"Pin error for {inc_id}: {e}")
    state.pinned_incident = None
    store["last_incident_id"] = None
```

#### 4. Memory Access Errors
```python
def _log(state: GraphState, msg: str) -> None:
    try:
        if state.logs is None:
            state.logs = []
        state.logs.append(msg)
    except Exception:
        pass  # Silent failure for instrumentation
```

### Error Recovery Patterns

1. **Graceful Degradation**: Fall back to simpler methods when advanced features fail
2. **Default Values**: Provide sensible defaults for missing data
3. **Silent Instrumentation**: Logging/timing failures don't break main flow
4. **Alternative Paths**: Multiple ways to achieve the same goal
5. **User-Friendly Messages**: Convert technical errors to helpful user messages

---

## Performance Considerations

### Timing Infrastructure

```python
def _timing(state: GraphState, name: str, t0: float) -> None:
    """Record execution time for performance monitoring"""
    try:
        if state.timings_ms is None:
            state.timings_ms = {}
        state.timings_ms[name] = round(_now_ms(t0), 2)
    except Exception:
        pass

def _now_ms(t0: float) -> float:
    """Calculate milliseconds elapsed since t0"""
    return (time.time() - t0) * 1000.0
```

### Performance Bottlenecks & Optimizations

```mermaid
graph TD
    subgraph "Performance Profile"
        ES_SEARCH[Elasticsearch Search<br/>~200-500ms]
        LLM_CALLS[LLM API Calls<br/>~1000-3000ms]
        MEMORY_OPS[Memory Operations<br/>~1-5ms]
        DATA_PROC[Data Processing<br/>~10-50ms]
    end

    subgraph "Optimization Strategies"
        CACHE[Response Caching]
        BATCH[Batch Processing]
        ASYNC[Async Operations]
        POOL[Connection Pooling]
    end

    ES_SEARCH --> CACHE
    LLM_CALLS --> BATCH
    MEMORY_OPS --> ASYNC
    DATA_PROC --> POOL
```

#### Elasticsearch Optimizations
- **Index Warming**: Pre-load frequently accessed data
- **Query Optimization**: Use filters before queries
- **Result Limiting**: Fetch only required fields
- **Connection Pooling**: Reuse HTTP connections

#### LLM API Optimizations
- **Prompt Caching**: Cache responses for identical prompts
- **Streaming**: Use streaming for long responses
- **Batching**: Combine multiple requests where possible
- **Model Selection**: Use appropriate model size for task complexity

#### Memory Optimizations
- **Lazy Loading**: Load data only when needed
- **Memory Limits**: Implement conversation history limits
- **Garbage Collection**: Clean up expired sessions
- **Data Serialization**: Efficient storage formats

### Scaling Considerations

#### Horizontal Scaling
```python
# Session isolation for multi-instance deployment
def get_session_store(session_id: str) -> Dict[str, Any]:
    """Get session-specific memory store"""
    if session_id not in _MEM:
        _MEM[session_id] = {
            "last_incident_id": None,
            "last_hits": [],
            "last_mode": None,
            "conversation_history": [],
        }
    return _MEM[session_id]
```

#### Production Architecture
- **Redis**: Distributed session storage
- **Load Balancer**: Route requests across instances
- **Database**: Persistent conversation history
- **Monitoring**: APM for performance tracking

---

## Deployment & Integration

### Integration Points

```mermaid
graph TD
    subgraph "External Dependencies"
        ES[Elasticsearch<br/>Incident Database]
        OPENAI[OpenAI API<br/>Language Models]
        AUTH[Authentication<br/>Service]
        MONITOR[Monitoring<br/>System]
    end

    subgraph "Application Layer"
        UI[Streamlit UI]
        API[REST API]
        WORKFLOW[Graph Workflow]
    end

    subgraph "Infrastructure"
        REDIS[Redis<br/>Session Store]
        DB[Database<br/>Audit Log]
        LOGS[Logging<br/>Service]
    end

    UI --> WORKFLOW
    API --> WORKFLOW
    WORKFLOW --> ES
    WORKFLOW --> OPENAI
    WORKFLOW --> REDIS
    WORKFLOW --> DB
    WORKFLOW --> LOGS
```

### Environment Configuration

```python
# Environment Variables
ES_HOST = os.getenv('ES_HOST', 'https://es-opendata.group.echonet:9200')
ES_INDEX_INCIDENT_NAME = os.getenv('ES_INDEX_INCIDENT_NAME', 'incident-index')
ES_MODEL_ID = os.getenv('ES_MODEL_ID', 'multilingual-e5-large')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')
```

### Deployment Checklist

#### Pre-deployment
- [ ] Environment variables configured
- [ ] SSL certificates installed
- [ ] Elasticsearch index created and populated
- [ ] OpenAI API key valid and has sufficient credits
- [ ] Redis instance available and configured
- [ ] Health check endpoints implemented

#### Deployment
- [ ] Application deployed to target environment
- [ ] Database migrations completed
- [ ] Cache warming executed
- [ ] Load balancer configured
- [ ] Monitoring dashboards set up

#### Post-deployment
- [ ] Smoke tests passed
- [ ] Performance benchmarks met
- [ ] Error rates within acceptable limits
- [ ] User acceptance testing completed
- [ ] Documentation updated

### Monitoring & Observability

#### Key Metrics
```python
# Performance Metrics
{
    "load_memory_ms": 2.34,
    "classify_ms": 1250.67,
    "retrieve_ms": 345.12,
    "draft_ms": 2100.45,
    "total_ms": 3698.58
}

# Business Metrics
{
    "intent_distribution": {
        "GENERAL": 0.25,
        "RESOLUTION": 0.65,
        "EXPLORE": 0.10
    },
    "decision_distribution": {
        "hit": 0.70,
        "fallback": 0.30
    },
    "user_satisfaction": 4.2
}
```

#### Alerting Rules
- **High Error Rate**: > 5% of requests failing
- **Slow Response Time**: > 10 seconds average response
- **Low Hit Rate**: < 50% of resolutions using similar incidents
- **API Quota**: < 10% remaining OpenAI credits

---

## Conclusion

The `graph_workflow.py` file implements a sophisticated, production-ready AI system that demonstrates several advanced patterns:

### Technical Excellence
- **Robust Error Handling**: Multiple fallback layers ensure system reliability
- **Performance Instrumentation**: Comprehensive timing and logging for optimization
- **Type Safety**: Pydantic models ensure data integrity
- **Async Architecture**: Non-blocking operations for better scalability

### Business Value
- **Intelligent Automation**: Reduces manual incident resolution time
- **Knowledge Leverage**: Makes historical incident data actionable
- **User Experience**: Provides contextual, citation-backed responses
- **Operational Efficiency**: Scales expert knowledge across support teams

### Architectural Strengths
- **Modular Design**: Clear separation of concerns
- **Extensible Framework**: Easy to add new intents and handlers
- **Configurable Behavior**: Tunable parameters for different use cases
- **Observable System**: Rich instrumentation for monitoring and debugging

This system represents a mature approach to building AI-powered workflow automation that balances sophistication with reliability, making it suitable for enterprise deployment in critical IT operations environments.
