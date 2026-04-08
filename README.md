# Nexus (prototype)

Multimodal variant interpretation **prototype** aligned with the internal PRD **v0.5 Alpha** slice: **SequenceAgent**, **ProteinAgent**, and **PopulationAgent** only (germline-focused demo path). This is **not** a clinical device; outputs are for engineering demos and further validation.

## Architecture

Flow: **normalize variant → orchestrator fan-out (async, per-agent timeout) → `EvidenceBundle` → simplified fusion → JSON**.

| Layer | Prototype behavior |
|--------|---------------------|
| Sequence | **Mock** splice/CADD/AlphaGenome stand-in (`surrogate_model=True`). Replace `MockSequenceProvider` with a licensed AlphaGenome or SpliceAI hook when available. |
| Protein | Optional scores from [`data/demo_protein_scores.json`](data/demo_protein_scores.json) keyed by `variant_id`; otherwise **deterministic hash-based** pseudo–REVEL/AlphaMissense for reproducibility. |
| Population | **Live** gnomAD GraphQL + NCBI ClinVar E-utilities when `httpx` client is wired; on ClinVar failure, flags **`CLINVAR: CACHED [date]`** and continues if other data exists. |
| Fusion | [`config/calibration_v0.yaml`](config/calibration_v0.yaml) (repo) or bundled [`src/nexus/fusion/calibration_v0.yaml`](src/nexus/fusion/calibration_v0.yaml): threshold → ACMG-like codes → **sum of log-odds + prior** (stand-in for full Tavtigian + MC). |
| Cellular / Phenotype | **Not implemented**; bundle fields remain `null`. |

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q
```

## Run API

```bash
uvicorn nexus.api.main:app --reload --app-dir src
```

- **`GET /`** — links to the demo UI and `/docs`.
- **`GET /ui/`** — **demo UI**: form to call `POST /v1/classify` and view JSON (same origin; no extra CORS setup).
- `GET /health` — liveness.
- `POST /v1/classify` — body: `variant` (`gene_symbol`, optional `chrom`/`pos`/`ref`/`alt` or `hgvs_c`, `assembly`, `variant_id`), optional `hpo_terms` (reserved), `context`, optional `request_id` (UUID).

Example:

```bash
curl -s -X POST localhost:8000/v1/classify \
  -H 'Content-Type: application/json' \
  -d '{"variant":{"variant_id":"GRCh38:1:100:A:G","assembly":"GRCh38","gene_symbol":"GENE1","chrom":"1","pos":100,"ref":"A","alt":"G"}}'
```

## Audit log

Append-only JSON lines (optional):

```bash
export NEXUS_AUDIT_LOG=/tmp/nexus_audit.jsonl
```

Each successful classification appends one record with `request_id`, `variant_id`, `missing_flags`, `latency_ms`, `posterior`, `acmg_class`, etc.

## Reproducibility

Same inputs, same calibration file, and the same agent backends (including mock/hash rules) yield the same structured output for CI and fusion golden tests.

## API / fusion accuracy (calibration v0)

**Clinical concordance is not claimed.** To check that the HTTP API and fusion layer behave as intended for **fixed evidence**, use the curated cases in [`tests/fixtures/api_accuracy_cases.yaml`](tests/fixtures/api_accuracy_cases.yaml) and run:

```bash
pytest tests/test_api_accuracy.py -v
```

Each case uses **stub agents** (deterministic evidence injected into the orchestrator), because the default `ProteinAgent` hash mock would otherwise make posteriors meaningless for threshold checks. See [`tests/API_ACCURACY_TEST_CASES.md`](tests/API_ACCURACY_TEST_CASES.md) for a short guide and how to extend cases.

## GitHub

To create the remote repository and push `main`, follow [`progress_notes/GITHUB_PUBLISH.md`](progress_notes/GITHUB_PUBLISH.md) (requires `gh auth login` or a manual empty repo + `git remote add`).

## License

Proprietary / internal unless otherwise stated.
