"""
Accuracy-style checks: POST /v1/classify with stub agents returning fixed evidence.

The default production-style app uses mock/hash protein scores; these tests instead
inject deterministic evidence so posterior and ACMG buckets match calibration v0.

Run: pytest tests/test_api_accuracy.py -v
Data: tests/fixtures/api_accuracy_cases.yaml
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
import yaml
from fastapi.testclient import TestClient

from nexus.api.main import app, get_orchestrator
from nexus.fusion.engine import BayesianFusionEngine
from nexus.models.evidence import PopulationEvidence, ProteinEvidence, SequenceEvidence
from nexus.orchestrator import NexusOrchestrator


class _FixedAgent:
    def __init__(self, evidence: Any):
        self._evidence = evidence

    async def gather(self, variant):
        return self._evidence


def _load_cases() -> list[dict[str, Any]]:
    path = Path(__file__).resolve().parent / "fixtures" / "api_accuracy_cases.yaml"
    with path.open(encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    return doc["cases"]


def _evidence_from_layer(kind: str, data: dict[str, Any] | None) -> Any:
    if data is None:
        return None
    if kind == "sequence":
        return SequenceEvidence.model_validate(data)
    if kind == "protein":
        return ProteinEvidence.model_validate(data)
    if kind == "population":
        return PopulationEvidence.model_validate(data)
    raise ValueError(kind)


def _orchestrator_for_case(case: dict[str, Any]) -> NexusOrchestrator:
    return NexusOrchestrator(
        sequence_agent=_FixedAgent(_evidence_from_layer("sequence", case.get("sequence"))),
        protein_agent=_FixedAgent(_evidence_from_layer("protein", case.get("protein"))),
        population_agent=_FixedAgent(_evidence_from_layer("population", case.get("population"))),
        fusion_engine=BayesianFusionEngine(),
        agent_timeout_s=5.0,
    )


def _assert_expectations(fusion: dict[str, Any], exp: dict[str, Any]) -> None:
    if "acmg_class" in exp:
        assert fusion["acmg_class"] == exp["acmg_class"]
    if "acmg_class_in" in exp:
        assert fusion["acmg_class"] in exp["acmg_class_in"]
    if "posterior_min" in exp:
        assert fusion["posterior"] >= exp["posterior_min"]
    if "posterior_max" in exp:
        assert fusion["posterior"] <= exp["posterior_max"]
    if "insufficient_evidence" in exp:
        assert fusion["insufficient_evidence"] is exp["insufficient_evidence"]
    if "curator_attention" in exp:
        assert fusion["curator_attention"] is exp["curator_attention"]
    if "conflict_score_min" in exp:
        assert fusion["conflict_score"] >= exp["conflict_score_min"]

    codes = {c["code"] for c in fusion.get("criteria", [])}

    for code in exp.get("criteria_contains", []):
        assert code in codes, f"expected criterion {code}, got {sorted(codes)}"

    for code in exp.get("criteria_excludes", []):
        assert code not in codes, f"did not expect criterion {code}, got {sorted(codes)}"

    if "criteria_contains_any" in exp:
        anyset = set(exp["criteria_contains_any"])
        assert codes & anyset, f"expected any of {sorted(anyset)}, got {sorted(codes)}"


@pytest.mark.parametrize("case", _load_cases(), ids=lambda c: c["id"])
def test_api_accuracy_case(case):
    orch = _orchestrator_for_case(case)
    app.dependency_overrides[get_orchestrator] = lambda: orch
    try:
        with TestClient(app) as client:
            body = {
                "variant": {
                    "variant_id": f"accuracy:{case['id']}",
                    "assembly": "GRCh38",
                    "gene_symbol": "ACCURACY",
                    "chrom": "1",
                    "pos": 1,
                    "ref": "A",
                    "alt": "C",
                },
                "context": "germline_hereditary",
                "request_id": str(uuid4()),
            }
            r = client.post("/v1/classify", json=body)
            assert r.status_code == 200, r.text
            fusion = r.json()["fusion"]
            _assert_expectations(fusion, case["expect"])
    finally:
        app.dependency_overrides.clear()


def test_accuracy_fixture_file_exists():
    p = Path(__file__).resolve().parent / "fixtures" / "api_accuracy_cases.yaml"
    assert p.is_file()
