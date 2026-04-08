from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from nexus.models.evidence import (
    CellularEvidence,
    PhenotypeEvidence,
    PopulationEvidence,
    ProteinEvidence,
    SequenceEvidence,
)


class EvidenceBundle(BaseModel):
    variant_id: str
    sequence: SequenceEvidence | None = None
    protein: ProteinEvidence | None = None
    cellular: CellularEvidence | None = None
    phenotype: PhenotypeEvidence | None = None
    population: PopulationEvidence | None = None
    missing_flags: list[str] = Field(default_factory=list)
    latency_ms: dict[str, float] = Field(default_factory=dict)
    request_id: UUID
