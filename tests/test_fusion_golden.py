from uuid import UUID

from nexus.fusion.engine import BayesianFusionEngine
from nexus.models.bundle import EvidenceBundle
from nexus.models.evidence import PopulationEvidence, ProteinEvidence, SequenceEvidence


def test_fusion_insufficient_modalities():
    engine = BayesianFusionEngine()
    bundle = EvidenceBundle(
        variant_id="t",
        sequence=None,
        protein=None,
        population=PopulationEvidence(gnomad_af=0.001),
        missing_flags=["sequence:no_data", "protein:no_data"],
        latency_ms={},
        request_id=UUID("00000000-0000-4000-8000-000000000001"),
    )
    out = engine.fuse(bundle)
    assert out.insufficient_evidence is True
    assert out.acmg_class == "VUS"
    assert out.confidence == "LOW"


def test_fusion_golden_pathogenic_signal():
    engine = BayesianFusionEngine()
    bundle = EvidenceBundle(
        variant_id="golden-1",
        sequence=SequenceEvidence(splice_delta_psi=0.55, surrogate_model=True),
        protein=ProteinEvidence(revel_score=0.95, alphamissense_score=None),
        population=PopulationEvidence(gnomad_af=1e-5),
        missing_flags=[],
        latency_ms={"sequence": 1, "protein": 1, "population": 1},
        request_id=UUID("00000000-0000-4000-8000-000000000002"),
    )
    out = engine.fuse(bundle)
    assert out.insufficient_evidence is False
    assert out.posterior > 0.85
    assert out.acmg_class in ("Likely Pathogenic", "Pathogenic")
    assert out.confidence == "HIGH"
    codes = {c.code for c in out.criteria}
    assert "PP3" in codes
    assert "PM2" in codes
    assert "PVS1" in codes


def test_fusion_golden_benign_ba1():
    engine = BayesianFusionEngine()
    bundle = EvidenceBundle(
        variant_id="golden-2",
        sequence=SequenceEvidence(splice_delta_psi=0.02),
        protein=ProteinEvidence(revel_score=0.01, alphamissense_score=0.01),
        population=PopulationEvidence(gnomad_af=0.12),
        missing_flags=[],
        latency_ms={},
        request_id=UUID("00000000-0000-4000-8000-000000000003"),
    )
    out = engine.fuse(bundle)
    assert "BA1" in {c.code for c in out.criteria}
    assert out.posterior < 0.15
    assert out.curator_attention or out.conflict_score >= 0
