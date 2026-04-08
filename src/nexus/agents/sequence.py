from __future__ import annotations

from typing import Protocol, runtime_checkable

from nexus.models.evidence import AlphagenomeTrack, SequenceEvidence
from nexus.models.requests import NormalizedVariant


@runtime_checkable
class SequenceEvidenceProvider(Protocol):
    async def regulatory_and_splice(self, variant: NormalizedVariant) -> SequenceEvidence: ...


class MockSequenceProvider:
    """Deterministic mock: no AlphaGenome license required. Hook for future Enformer/AlphaGenome."""

    async def regulatory_and_splice(self, variant: NormalizedVariant) -> SequenceEvidence:
        h = hash(variant.variant_id) % 1000
        splice = (h % 100) / 100.0
        cadd = float(5 + (h % 30))
        tracks = [
            AlphagenomeTrack(name="mock_splice_junction", value=splice * 0.8, cell_type="mock_cortex"),
        ]
        return SequenceEvidence(
            splice_delta_psi=splice,
            alphagenome_tracks=tracks,
            cadd_phred=cadd,
            tissue_mask={"mock_tissue": 1.0},
            surrogate_model=True,
        )


class SequenceAgent:
    def __init__(self, provider: SequenceEvidenceProvider | None = None):
        self._provider = provider or MockSequenceProvider()

    async def gather(self, variant: NormalizedVariant) -> SequenceEvidence | None:
        try:
            return await self._provider.regulatory_and_splice(variant)
        except Exception:
            return None
