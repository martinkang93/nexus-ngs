"""
Scenario tests for the Nexus prototype API and response shape.

Run: pytest tests/test_tool_scenarios.py -v
"""

from __future__ import annotations

import json
from uuid import UUID, uuid4

import pytest

_FUSION_KEYS = {
    "posterior",
    "credible_interval_90",
    "acmg_class",
    "criteria",
    "per_layer_log_odds",
    "confidence",
    "conflict_score",
    "curator_attention",
    "insufficient_evidence",
    "user_flags",
    "calibration_version",
    "narrative",
}

_BUNDLE_TOP_KEYS = {
    "variant_id",
    "sequence",
    "protein",
    "cellular",
    "phenotype",
    "population",
    "missing_flags",
    "latency_ms",
    "request_id",
}


def _classify_body(**kwargs):
    base = {
        "variant": {
            "variant_id": "GRCh38:1:200:C:T",
            "assembly": "GRCh38",
            "gene_symbol": "GENE1",
            "chrom": "1",
            "pos": 200,
            "ref": "C",
            "alt": "T",
        },
        "hpo_terms": [],
        "context": "germline_hereditary",
    }
    base.update(kwargs)
    return base


def test_classify_response_shape(client_no_population):
    body = _classify_body()
    body["request_id"] = str(uuid4())
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200
    data = r.json()
    assert set(data.keys()) >= {"normalized", "bundle", "fusion"}
    assert set(data["fusion"].keys()) >= _FUSION_KEYS
    assert set(data["bundle"].keys()) >= _BUNDLE_TOP_KEYS
    assert data["bundle"]["cellular"] is None
    assert data["bundle"]["phenotype"] is None
    UUID(data["bundle"]["request_id"])


def test_classify_alias_path_matches_v1(client_no_population):
    body = _classify_body()
    a = client_no_population.post("/v1/classify", json=body).json()
    b = client_no_population.post("/classify", json=body).json()
    assert a["bundle"]["variant_id"] == b["bundle"]["variant_id"]
    assert a["fusion"]["acmg_class"] == b["fusion"]["acmg_class"]


def test_classify_hgvs_only_variant(client_no_population):
    body = {
        "variant": {
            "variant_id": "GRCh38:BRCA1:c.1234A>G",
            "assembly": "GRCh38",
            "gene_symbol": "BRCA1",
            "hgvs_c": "c.1234A>G",
        },
        "hpo_terms": ["HP:0001250"],
        "context": "germline_hereditary",
    }
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200
    data = r.json()
    assert "c.1234A>G" in data["normalized"]["variant_id"]
    assert data["bundle"]["population"] is None
    assert any("population:no_data" in f for f in data["bundle"]["missing_flags"])


def test_classify_with_hpo_terms_passthrough(client_no_population):
    body = _classify_body(hpo_terms=["HP:0001250", "HP:0000707", "HP:0003202"])
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200


@pytest.mark.parametrize(
    "context",
    ["germline_hereditary", "somatic_tumor", "pharmacogenomic", "population_screening"],
)
def test_classify_all_context_literals(client_no_population, context):
    body = _classify_body(context=context)
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200


def test_classify_demo_protein_scores_lookup(client_no_population):
    """Variant ID must match data/demo_protein_scores.json after normalization."""
    body = {
        "variant": {
            "variant_id": "tmp",
            "assembly": "GRCh38",
            "gene_symbol": "BRCA1",
            "chrom": "17",
            "pos": 43044295,
            "ref": "A",
            "alt": "G",
        },
        "context": "germline_hereditary",
    }
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200
    prot = r.json()["bundle"]["protein"]
    assert prot is not None
    assert prot["revel_score"] == pytest.approx(0.95)
    assert prot["alphamissense_score"] == pytest.approx(0.02)
    assert prot["domain_disruption"] == "mock_BRCT"


def test_classify_missing_variant_422(client_no_population):
    r = client_no_population.post("/v1/classify", json={"hpo_terms": []})
    assert r.status_code == 422


def test_classify_missing_gene_symbol_422(client_no_population):
    r = client_no_population.post(
        "/v1/classify",
        json={"variant": {"variant_id": "x", "assembly": "GRCh38"}},
    )
    assert r.status_code == 422


def test_classify_invalid_context_422(client_no_population):
    body = _classify_body()
    body["context"] = "not_a_valid_context"
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 422


def test_classify_request_id_echoed_on_bundle(client_no_population):
    rid = uuid4()
    body = _classify_body(request_id=str(rid))
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200
    assert r.json()["bundle"]["request_id"] == str(rid)


def test_audit_log_appends_json_line(client_no_population, tmp_path, monkeypatch):
    logf = tmp_path / "audit.jsonl"
    monkeypatch.setenv("NEXUS_AUDIT_LOG", str(logf))
    body = _classify_body()
    r = client_no_population.post("/v1/classify", json=body)
    assert r.status_code == 200
    text = logf.read_text(encoding="utf-8").strip()
    assert text
    rec = json.loads(text.splitlines()[-1])
    assert rec["event"] == "classify"
    assert "request_id" in rec
    assert "posterior" in rec


def test_population_missing_does_not_fail_classification(client_no_population):
    r = client_no_population.post("/v1/classify", json=_classify_body())
    assert r.status_code == 200
    data = r.json()
    assert data["fusion"]["insufficient_evidence"] is False
    assert data["fusion"]["confidence"] in ("HIGH", "REDUCED", "LOW")
