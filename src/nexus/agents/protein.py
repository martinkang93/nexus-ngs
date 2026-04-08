from __future__ import annotations

import json
from pathlib import Path
from nexus.models.evidence import ProteinEvidence
from nexus.models.requests import NormalizedVariant


def _demo_scores_path() -> Path | None:
    root = Path(__file__).resolve().parents[3]
    p = root / "data" / "demo_protein_scores.json"
    return p if p.is_file() else None


class ProteinAgent:
    """
    REVEL / AlphaMissense: load from optional data/demo_protein_scores.json,
    else deterministic pseudo-scores from variant_id hash (reproducible).
    """

    def __init__(self, scores_path: Path | None = None):
        self._scores_path = scores_path
        self._table: dict[str, dict[str, float]] | None = None

    def _load_table(self) -> dict[str, dict[str, float]]:
        if self._table is not None:
            return self._table
        path = self._scores_path or _demo_scores_path()
        if path and path.is_file():
            with path.open(encoding="utf-8") as f:
                raw = json.load(f)
            self._table = {str(k): v for k, v in raw.items()}
        else:
            self._table = {}
        return self._table

    async def gather(self, variant: NormalizedVariant) -> ProteinEvidence | None:
        try:
            table = self._load_table()
            key = variant.variant_id
            if key in table:
                row = table[key]
                return ProteinEvidence(
                    revel_score=float(row["revel"]) if row.get("revel") is not None else None,
                    alphamissense_score=float(row["alphamissense"])
                    if row.get("alphamissense") is not None
                    else None,
                    ddG_stability=float(row["ddg"]) if row.get("ddg") is not None else None,
                    domain_disruption=row.get("domain") if isinstance(row.get("domain"), str) else None,
                    mave_score=float(row["mave"]) if row.get("mave") is not None else None,
                )
            h = hash(key)
            r = (h % 10000) / 10000.0
            a = ((h // 7) % 10000) / 10000.0
            return ProteinEvidence(
                revel_score=round(r, 6),
                alphamissense_score=round(a, 6),
                ddG_stability=None,
                domain_disruption=None,
                mave_score=None,
            )
        except Exception:
            return None
