from __future__ import annotations
from typing import Any, Dict, List, Optional, Union, Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator

Intent = Literal["GENERAL", "RESOLUTION", "EXPLORE"]
Mode = Literal["hit", "fallback"]

JsonObj = Dict[str, Any]
CIValue = Union[JsonObj, str, None]

class Incident(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: Optional[str] = None
    number: Optional[str] = None
    short_description: Optional[str] = None
    description: Optional[str] = None
    cmdb_ci: Optional[Any] = None
    business_service: Optional[Any] = None
    priority: Optional[str] = None
    state_display: Optional[str] = None
    u_environment: Optional[str] = None
    opened_at: Optional[str] = None
    risk: Optional[str] = None


class IncidentHit(BaseModel):
    id: str = Field(alias="_id")
    score: float = Field(alias="_score")
    source: Dict[str, Any] = Field(alias="_source")
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

class Decision(BaseModel):
    mode: Mode
    best_score: float

class AnswerPacket(BaseModel):
    answer: str
    mode: Mode
    best_score: float
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    pinned: Optional[Incident] = None
    hits: List[IncidentHit] = Field(default_factory=list)
    timings_ms: Dict[str, float] = Field(default_factory=dict)

class GraphState(BaseModel):
    user_query: str
    incident_id: Optional[str] = None


    ui_top_k: int = 5
    ui_min_score: float = 0.30
    ui_priorities: List[int] = Field(default_factory=list)
    ui_states: List[str] = Field(default_factory=list)

    intent: Optional[Intent] = None
    pinned_incident: Optional[Incident] = None
    hits: List[IncidentHit] = Field(default_factory=list)
    decision: Optional[Decision] = None

    draft: Optional[str] = None
    answer: Optional[str] = None
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    timings_ms: Dict[str, float] = Field(default_factory=dict)
    logs: List[str] = Field(default_factory=list)
