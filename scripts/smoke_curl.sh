#!/usr/bin/env bash
# Manual smoke tests against a running Nexus API.
# Usage: ./scripts/smoke_curl.sh [BASE_URL]
# Start server first: uvicorn nexus.api.main:app --app-dir src --port 8000

set -euo pipefail
BASE="${1:-http://127.0.0.1:8000}"

echo "== Health =="
curl -sfS "${BASE}/health" | jq .

echo "== Classify (genomic coordinates, no population if gnomAD/ClinVar blocked) =="
curl -sfS -X POST "${BASE}/v1/classify" \
  -H 'Content-Type: application/json' \
  -d '{
    "variant": {
      "variant_id": "GRCh38:1:100:A:G",
      "assembly": "GRCh38",
      "gene_symbol": "GENE1",
      "chrom": "1",
      "pos": 100,
      "ref": "A",
      "alt": "G"
    },
    "hpo_terms": ["HP:0001250", "HP:0000707", "HP:0003202"],
    "context": "germline_hereditary"
  }' | jq '.fusion.acmg_class, .fusion.posterior, .bundle.missing_flags'

echo "== Classify (HGVS-only; population may be empty without liftover) =="
curl -sfS -X POST "${BASE}/v1/classify" \
  -H 'Content-Type: application/json' \
  -d '{
    "variant": {
      "variant_id": "GRCh38:BRCA1:c.1234A>G",
      "assembly": "GRCh38",
      "gene_symbol": "BRCA1",
      "hgvs_c": "c.1234A>G"
    },
    "context": "germline_hereditary"
  }' | jq '.normalized.variant_id, .bundle.population'

echo "== Classify (demo protein row from data/demo_protein_scores.json) =="
curl -sfS -X POST "${BASE}/v1/classify" \
  -H 'Content-Type: application/json' \
  -d '{
    "variant": {
      "variant_id": "tmp",
      "assembly": "GRCh38",
      "gene_symbol": "BRCA1",
      "chrom": "17",
      "pos": 43044295,
      "ref": "A",
      "alt": "G"
    },
    "context": "germline_hereditary"
  }' | jq '.bundle.protein'

echo "OK — smoke_curl finished"
