from pydantic import BaseModel, Field
from typing import List

class UIConfig(BaseModel):
    top_k: int = 8
    min_score: float = 0.35
    priorities: List[int] = Field(default_factory=lambda: [1, 2, 3])
    states: List[str] = Field(default_factory=lambda: ["Closed", "Resolved"])
    debug: bool = False

class RuntimeConfig(BaseModel):
    demo_mode: bool = True
    resolution_keywords: List[str] = Field(default_factory=lambda: [
        "error", "incident", "fix", "resolve", "failed",
        "issue", "crash", "down", "timeout", "investigate", "root cause"
    ])

class IncidentConfig(BaseModel):
   INC_KEYS: List[str] = [
    'number',
    'opened_at',
    'active',
    'phase_state',
    'state_display'
    'priority',
    'risk',
    'u_environment',
    'short_description',
    'description',
    'cmdb_ci',
    'business_service'
    ]

DEFAULT_UI = UIConfig()
DEFAULT_RUNTIME = RuntimeConfig()
CONFIG = IncidentConfig()

