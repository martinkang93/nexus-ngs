from __future__ import annotations

from pydantic import BaseModel, Field


class CriterionAssignment(BaseModel):
    code: str
    strength: str
    source_layer: str
    justification: str


class FusionOutput(BaseModel):
    posterior: float
    credible_interval_90: tuple[float, float]
    acmg_class: str
    criteria: list[CriterionAssignment] = Field(default_factory=list)
    per_layer_log_odds: dict[str, float] = Field(default_factory=dict)
    confidence: str
    conflict_score: float = 0.0
    curator_attention: bool = False
    insufficient_evidence: bool = False
    user_flags: list[str] = Field(default_factory=list)
    calibration_version: str = ""
    narrative: str = ""
