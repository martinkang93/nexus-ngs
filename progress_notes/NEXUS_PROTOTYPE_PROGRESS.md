# Nexus prototype — progress report

**Date:** April 2026  
**Repository:** `nexus_ngs`  
**Purpose:** This document summarizes what has been built so far against the internal PRD’s **v0.5 Alpha** slice (three evidence agents, germline-oriented demo path). It separates **real integrations**, **prototype / mock behavior**, and **not implemented** items, then lists **recommended next steps**.

---

## 1. Goals and alignment

The product vision (full Nexus) includes five parallel agents, a full Bayesian fusion engine, multimodal data, regulatory packaging, and enterprise infra. **This codebase implements an engineering prototype** that:

- Follows the **fan-out → `EvidenceBundle` → fusion → JSON** pattern described in the architecture.
- Ships **three agents**: **Sequence**, **Protein**, **Population** only.
- Exposes a **FastAPI** service and a **browser demo UI**.
- Uses **Pydantic** contracts compatible with the PRD-style **`EvidenceBundle`** (including nullable `cellular` and `phenotype`).

**It does not** claim clinical validity, FDA/IVDR readiness, or concordance with expert classifications.

---

## 2. What was implemented (explicit inventory)

### 2.1 Package and dependencies

| Item | Location / notes |
|------|------------------|
| Python package `nexus` (src layout) | `src/nexus/` |
| Project metadata | `pyproject.toml` — FastAPI, Uvicorn, Pydantic v2, httpx, PyYAML; dev: pytest, pytest-asyncio, pytest-httpx |
| Static UI packaged with wheel | `pyproject.toml` `[tool.setuptools.package-data]` → `nexus.api.static/*` |

### 2.2 Data models (contracts)

| Model / file | Role |
|--------------|------|
| `NormalizedVariant`, `ClassifyRequest` | `src/nexus/models/requests.py` — API input; interim `variant_id` (not full GA4GH VRS v2). |
| `SequenceEvidence`, `ProteinEvidence`, `PopulationEvidence`, `CellularEvidence`, `PhenotypeEvidence`, `AlphagenomeTrack` | `src/nexus/models/evidence.py` — per-layer outputs. |
| `EvidenceBundle` | `src/nexus/models/bundle.py` — orchestrator output; `missing_flags`, `latency_ms`, `request_id`. |
| `FusionOutput`, `CriterionAssignment` | `src/nexus/models/fusion.py` — posterior, CI tuple, ACMG class string, criteria list, `per_layer_log_odds`, flags. |
| `ClassifyResponse` | `src/nexus/models/responses.py` — API wrapper: `normalized`, `bundle`, `fusion`. |

### 2.3 Ingestion

| Component | Location | Behavior |
|-----------|----------|----------|
| `VariantNormalizer` | `src/nexus/ingest/variant_normalizer.py` | Parses a minimal VCF line or HGVS c. + gene; builds interim `variant_id`; `normalize_from_classify_request()` refreshes `variant_id` when coordinates present. |

**Not implemented:** Left-alignment, complex allele decomposition, Ensembl transcript resolution, GA4GH VRS v2 computed IDs (`vrs-python`).

### 2.4 HTTP clients (Population layer)

| Client | Location | Behavior |
|--------|----------|----------|
| `GnomadClient` | `src/nexus/clients/gnomad.py` | POST to gnomAD browser **GraphQL** (`https://gnomad.broadinstitute.org/api/`), dataset `gnomad_r4`, parses joint/genome AF and optional ancestry breakdown from `fafmax`. |
| `ClinVarClient` | `src/nexus/clients/clinvar.py` | NCBI **E-utilities** `esearch` + `esummary` on `clinvar`; derives a coarse star estimate from review status text. |

These are **real network calls** when the orchestrator wires them with a shared `httpx.AsyncClient`.

### 2.5 Agents

| Agent | Location | Behavior |
|-------|----------|----------|
| `SequenceAgent` + `MockSequenceProvider` | `src/nexus/agents/sequence.py` | **`SequenceEvidenceProvider` protocol**; default provider returns **deterministic mock** splice delta, CADD-like value, fake AlphaGenome tracks, `surrogate_model=True`. No SpliceAI, Pangolin, or AlphaGenome API. |
| `ProteinAgent` | `src/nexus/agents/protein.py` | Optional lookup in **`data/demo_protein_scores.json`** keyed by `variant_id`; otherwise **hash-derived** pseudo REVEL / AlphaMissense (reproducible, not biological). No AlphaFold, ESM-2, MAVE pipelines. |
| `PopulationAgent` | `src/nexus/agents/population.py` | If `GnomadClient` / `ClinVarClient` are passed, performs **live** queries when coordinates (and search terms) allow; on ClinVar failure sets **`clinvar_cached`** and date, still returns partial evidence if gnomAD succeeded. |

### 2.6 Orchestration

| Component | Location | Behavior |
|-----------|----------|----------|
| `NexusOrchestrator` | `src/nexus/orchestrator.py` | `asyncio` parallel `gather` with **`asyncio.wait_for`** per agent (default **45s** configurable); records **`latency_ms`**; **`missing_flags`** (`timeout`, `api_error`, `no_data`); builds `EvidenceBundle`; calls fusion; **`append_audit_record()`** when `NEXUS_AUDIT_LOG` is set. |

**Not implemented:** Redis/RocksDB caches, circuit breakers, cross-agent messaging, Phenotype/Cellular agents.

### 2.7 Fusion (Bayesian-style prototype)

| Component | Location | Behavior |
|-----------|----------|----------|
| Calibration YAML | `config/calibration_v0.yaml` and bundled `src/nexus/fusion/calibration_v0.yaml` | Prior, min modalities, log-odds weights, REVEL / AlphaMissense / SpliceAI / gnomAD thresholds (subset of PRD Appendix A style). |
| `load_calibration()` | `src/nexus/fusion/calibration.py` | Prefers repo `config/` if present, else bundled YAML. |
| `BayesianFusionEngine` | `src/nexus/fusion/engine.py` | Maps scores → ACMG-like **criteria**; sums **log-odds + logit(prior)**; **sigmoid** posterior; **90% CI** is a **simple width heuristic** (not Monte Carlo over calibration uncertainty). **Conflict score** when pathogenic vs benign codes co-occur. **`insufficient_evidence`** if fewer than `min_modalities_for_classification` (default 2). ACMG bucket thresholds (e.g. Likely Pathogenic **≥ 0.85** posterior). |

**Not implemented:** Tavtigian points-based full system, ClinGen VCEP gene-specific priors from DB, cross-modal transformer, narrative LLM.

### 2.8 API surface

| Route | Location | Notes |
|-------|----------|-------|
| `GET /` | `src/nexus/api/main.py` | Links to demo UI, OpenAPI, health. |
| `GET /health` | same | JSON version + status. |
| `POST /v1/classify`, `POST /classify` | same | `ClassifyRequest` → orchestrator → `ClassifyResponse`. |
| `GET /ui/` | `StaticFiles` on `src/nexus/api/static/` | Demo SPA: form + **Results** panel (per-layer cards + fusion hero + raw JSON `<details>`). |
| `get_orchestrator` + `Depends` | same | Enables pytest **dependency overrides** for stub orchestrators. |

Lifespan: constructs shared **`httpx.AsyncClient`**, **`GnomadClient`**, **`ClinVarClient`**, default **`NexusOrchestrator`** with real population clients.

### 2.9 Audit

| Component | Location | Behavior |
|-----------|----------|----------|
| `append_audit_record` | `src/nexus/audit.py` | If env **`NEXUS_AUDIT_LOG`** points to a file path, appends **one JSON line** per classification (event, request_id, variant_id, latencies, posterior, ACMG class, insufficient flag). |

### 2.10 Tests and tooling

| Artifact | Purpose |
|----------|---------|
| `tests/conftest.py` | Shared `client_no_population` fixture (API tests without external HTTP). |
| `tests/test_api.py`, `tests/test_tool_scenarios.py` | Health, classify, validation, demo UI routes, demo protein JSON row, audit log, etc. |
| `tests/test_fusion_golden.py` | Fusion engine behavior on constructed bundles. |
| `tests/test_orchestrator.py` | Orchestrator + missing population. |
| `tests/test_population_client.py` | gnomAD + ClinVar clients with **pytest-httpx** mocks. |
| `tests/test_variant_normalizer.py` | Normalizer unit tests. |
| `tests/fixtures/api_accuracy_cases.yaml` + `tests/test_api_accuracy.py` | **Stub agents** + API calls to assert **calibration-consistent** outputs (not clinical truth). |
| `tests/API_ACCURACY_TEST_CASES.md` | Human-readable guide to accuracy fixtures. |
| `scripts/smoke_curl.sh` | Manual curl smoke against a running server. |
| `README.md` | Setup, run, UI URL, audit env, accuracy test pointer. |

---

## 3. Mock vs actually implemented (summary table)

| Area | Actually implemented (real or deterministic code path) | Mock / stub / simplified |
|------|----------------------------------------------------------|---------------------------|
| **Sequence** | Schema, orchestration, timeouts, UI display | **All** sequence biology: mock splice/CADD/tracks; `surrogate_model=True`; no SpliceAI, AlphaGenome, Enformer. |
| **Protein** | Schema, optional **`data/demo_protein_scores.json`** lookup | Default scores are **hash of `variant_id`**; not REVEL/AlphaMissense databases; no AlphaFold/ESM/MAVE. |
| **Population** | **gnomAD GraphQL** + **ClinVar E-utilities** when client + coordinates/search work | Queries can fail (network, query mismatch); ClinVar “stars” are **heuristic** from text; no UKBB penetrance tables. |
| **Cellular** | Always `null` in bundle | **Not implemented** (scGPT, GTEx, RNA-seq, etc.). |
| **Phenotype** | Always `null`; API accepts **HPO list** for future use | **Not implemented** (Exomiser, GestaltMML, MME, etc.). |
| **Fusion** | YAML thresholds, criteria mapping, logistic posterior, conflict/insufficient flags | **Not** full Bayesian calibration / MC CI / VCEP priors DB / cross-modal attention / GPT narrative (narrative is template-like string from engine). |
| **Variant ID** | Interim string from assembly:chrom:pos:ref:alt or assembly:gene:hgvs | **Not** GA4GH VRS v2 computed identifiers. |
| **Output formats** | JSON only | No FHIR, PDF ACMG worksheet, LIMS adapters. |
| **Infra** | Single process FastAPI | No K8s, GPU inference, Redis, RocksDB, Triton, multi-region. |
| **Security / compliance** | None specific | No OAuth/RBAC, BAA, encryption beyond TLS if you terminate upstream. |

---

## 4. Demo UI (`/ui/`)

- **Implemented:** Single-page form (assembly, gene, genomic or HGVS, HPO, context); `fetch` to **`POST /v1/classify`**; **Results** view with normalized variant, **Bayesian fusion** summary (posterior, CI, ACMG badge, criteria, per-layer log-odds, flags, narrative), **per-evidence cards** (sequence, protein, population), explicit placeholders for cellular/phenotype, collapsible raw JSON.
- **Limitation:** What you see for sequence/protein still reflects **mock/hash** agents unless you extend the backend; population reflects **live** calls when coordinates allow.

---

## 5. Next steps (recommended order)

### 5.1 Ground truth and evaluation

1. **Curate a labeled variant set** (even tens of variants) with reference ACMG class and key criteria; run batch jobs through the API and track precision/recall **against that set** (separate from the stub-based calibration tests).
2. **Document** that stub tests (`test_api_accuracy.py`) validate **internal consistency** of YAML + engine, not clinical accuracy.

### 5.2 Replace mocks with real tools (incremental)

1. **Sequence:** Add optional **SpliceAI** (local GPU or remote endpoint) behind `SequenceEvidenceProvider`; keep mock as fallback.
2. **Sequence (regulatory):** If licensing allows, add **AlphaGenome** or document **Enformer** / precomputed tracks fallback as in PRD.
3. **Protein:** Integrate **REVEL** / **AlphaMissense** lookup tables or APIs for GRCh38 missense; scope to positions in VCF for batch jobs.
4. **Population:** Harden ClinVar query strings (HGVS-aware); add **cached snapshots** for offline demo; optional **BigQuery gnomAD** for batch.

### 5.3 Product and architecture

1. **Phenotype agent (minimal):** Exomiser CLI or API wrapper + pass HPO terms from request into `PhenotypeEvidence`.
2. **VRS v2:** Introduce `vrs-python` for canonical IDs and cache keys.
3. **Missing modality handler:** Implement PRD-style CI inflation rules and evidence-strength demotion when layers are absent (partially present today).
4. **Persistence:** Optional Postgres/SQLite for audit + reproducibility hashes (model + DB versions).

### 5.4 Operations

1. **Dockerfile** + compose for API + optional score databases.
2. **CORS** if the UI is hosted on another origin.
3. **Rate limiting** and API keys if exposed beyond localhost.

### 5.5 Regulatory and product (if targeting clinical)

1. Intended-use statement, SOUP list, risk file, and validation protocol **outside** this repo’s scope but should drive what you implement next (e.g. locked calibration tables, versioned golden outputs).

---

## 6. Quick verification commands

```bash
pip install -e ".[dev]"
pytest -q
pytest tests/test_api_accuracy.py -v
uvicorn nexus.api.main:app --app-dir src
# Browser: http://127.0.0.1:8000/ui/
```

---

*This file is a snapshot of the prototype state; update it when major components move from mock to real or when scope changes.*
