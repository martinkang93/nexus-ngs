# API accuracy test cases (prototype)

These cases validate **fusion + HTTP wiring** against [`config/calibration_v0.yaml`](../config/calibration_v0.yaml) (or the bundled copy under `src/nexus/fusion/`). They do **not** prove clinical correctness against expert truth sets.

## Why stub agents?

With the default server, `ProteinAgent` often returns **hash-derived** REVEL/AlphaMissense-like numbers, so the same genomic variant is not tied to real pathogenicity. **Accuracy of thresholds** (PP3, BA1, PM2, etc.) is therefore checked by injecting **fixed** `SequenceEvidence` / `ProteinEvidence` / `PopulationEvidence` in [`test_api_accuracy.py`](test_api_accuracy.py).

## Defined scenarios

| ID | Intent |
|----|--------|
| `pathogenic_rare_missense_strong_splice` | Strong splice + strong REVEL + rare AF → high posterior, LP/P, criteria include PVS1, PP3, PM2. |
| `benign_standalone_population` | BA1-level AF + benign protein scores → very low posterior, BA1 (+ BP4). |
| `conflicting_pathogenic_protein_vs_benign_population` | Strong PP3 signal but BA1 → `curator_attention`, high `conflict_score`. |
| `insufficient_single_modality_population_only` | Only one successful modality → `insufficient_evidence` (min modalities = 2). |
| `borderline_vus_revel_common_allele_bs1` | Opposing population (BS1) and protein (PP3 Moderate) → posterior in VUS band for v0 weights. |
| `pm2_only_from_population_two_modalities` | Rare AF PM2 without strong PP3; two modalities present. |

Source of truth for inputs/expectations: [`fixtures/api_accuracy_cases.yaml`](fixtures/api_accuracy_cases.yaml).

## Run

```bash
pytest tests/test_api_accuracy.py -v
```

## Add a case

1. Append a new `- id:` block under `cases:` in [`fixtures/api_accuracy_cases.yaml`](fixtures/api_accuracy_cases.yaml).
2. Set `sequence` / `protein` / `population` to `null` (layer absent) or to a dict of model fields (see Pydantic models in `src/nexus/models/evidence.py`).
3. Under `expect`, use any of: `acmg_class`, `acmg_class_in`, `posterior_min` / `posterior_max`, `criteria_contains`, `criteria_excludes`, `criteria_contains_any`, `insufficient_evidence`, `curator_attention`, `conflict_score_min`.

Re-run pytest; the new case is picked up automatically.

## Live API note

Hitting `POST /v1/classify` on a running server **without** replacing agents does **not** reproduce these cases: population may be empty without coordinates, and protein scores are mock/hash-based. Use the pytest module above for **calibration-accuracy** checks.
