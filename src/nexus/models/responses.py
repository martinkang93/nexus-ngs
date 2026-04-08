from __future__ import annotations

from pydantic import BaseModel

from nexus.models.bundle import EvidenceBundle
from nexus.models.fusion import FusionOutput
from nexus.models.requests import NormalizedVariant


class ClassifyResponse(BaseModel):
    normalized: NormalizedVariant
    bundle: EvidenceBundle
    fusion: FusionOutput
