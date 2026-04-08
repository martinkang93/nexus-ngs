from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from nexus.fusion.calibration import load_calibration
from nexus.models.bundle import EvidenceBundle
from nexus.models.fusion import CriterionAssignment, FusionOutput


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _classify_posterior(p: float) -> str:
    if p >= 0.99:
        return "Pathogenic"
    if p >= 0.85:
        return "Likely Pathogenic"
    if p <= 0.01:
        return "Benign"
    if p <= 0.1:
        return "Likely Benign"
    return "VUS"


class BayesianFusionEngine:
    """Prototype fusion: calibrated thresholds → criteria → sum of log-odds + prior."""

    def __init__(self, calibration: dict[str, Any] | None = None, calibration_path: Path | None = None):
        self.calibration = calibration if calibration is not None else load_calibration(calibration_path)

    def fuse(self, bundle: EvidenceBundle) -> FusionOutput:
        cal = self.calibration
        lo = cal["log_odds"]
        criteria: list[CriterionAssignment] = []
        per_layer: dict[str, float] = {"sequence": 0.0, "protein": 0.0, "population": 0.0}
        user_flags: list[str] = []

        present = sum(
            1
            for x in (bundle.sequence, bundle.protein, bundle.population)
            if x is not None
        )
        min_m = int(cal.get("min_modalities_for_classification", 2))
        missing_extra = max(0, min_m - present)
        ci_inflate = float(cal.get("ci_inflation_per_missing", 0.05)) * missing_extra

        if present < min_m:
            return FusionOutput(
                posterior=0.5,
                credible_interval_90=(max(0.0, 0.5 - 0.25 - ci_inflate), min(1.0, 0.5 + 0.25 + ci_inflate)),
                acmg_class="VUS",
                criteria=[],
                per_layer_log_odds=per_layer,
                confidence="LOW",
                insufficient_evidence=True,
                user_flags=["CLASSIFICATION_INSUFFICIENT — fewer than minimum successful modalities"],
                calibration_version=str(cal.get("version", "v0")),
                narrative="Insufficient multimodal evidence for automated classification in this prototype.",
            )

        if bundle.sequence and bundle.sequence.surrogate_model:
            user_flags.append("SEQUENCE: SURROGATE MODEL")

        self._apply_sequence(bundle, cal, lo, criteria, per_layer)
        self._apply_protein(bundle, cal, lo, criteria, per_layer)
        self._apply_population(bundle, cal, lo, criteria, per_layer)

        if bundle.population and bundle.population.clinvar_cached:
            user_flags.append(
                f"CLINVAR: CACHED [{bundle.population.clinvar_cache_date or 'unknown'}]"
            )

        total_logit = float(cal["prior_logit"]) + sum(per_layer.values())
        posterior = _sigmoid(total_logit)

        path_codes = {c.code for c in criteria if c.code in cal.get("conflict", {}).get("pathogenic_codes", [])}
        ben_codes = {c.code for c in criteria if c.code in cal.get("conflict", {}).get("benign_codes", [])}
        conflict_score = 0.0
        if path_codes and ben_codes:
            conflict_score = min(1.0, 0.5 + 0.1 * (len(path_codes) + len(ben_codes)))

        ci_half = 0.08 + ci_inflate + (0.04 if conflict_score > 0.5 else 0.0)
        low = max(0.0, posterior - ci_half)
        high = min(1.0, posterior + ci_half)

        confidence = "HIGH" if present >= 3 else "REDUCED"

        narrative_parts = [
            f"Prototype fusion (calibration {cal.get('version')}) using {present} evidence layer(s)."
        ]
        if criteria:
            narrative_parts.append(
                " ".join(f"{c.code} ({c.strength})" for c in criteria[:5])
                + ("…" if len(criteria) > 5 else "")
            )

        return FusionOutput(
            posterior=round(posterior, 6),
            credible_interval_90=(round(low, 6), round(high, 6)),
            acmg_class=_classify_posterior(posterior),
            criteria=criteria,
            per_layer_log_odds={k: round(v, 6) for k, v in per_layer.items()},
            confidence=confidence,
            conflict_score=round(conflict_score, 4),
            curator_attention=conflict_score > 0.5,
            insufficient_evidence=False,
            user_flags=user_flags,
            calibration_version=str(cal.get("version", "v0")),
            narrative=" ".join(narrative_parts),
        )

    def _apply_sequence(
        self,
        bundle: EvidenceBundle,
        cal: dict[str, Any],
        lo: dict[str, float],
        criteria: list[CriterionAssignment],
        per_layer: dict[str, float],
    ) -> None:
        seq = bundle.sequence
        if not seq or seq.splice_delta_psi is None:
            return
        th = cal["spliceai"]
        d = seq.splice_delta_psi
        if d >= th["pvs1_modifier"]:
            criteria.append(
                CriterionAssignment(
                    code="PVS1",
                    strength="modifier",
                    source_layer="sequence",
                    justification=f"SpliceAI max delta score {d:.3f} ≥ {th['pvs1_modifier']}",
                )
            )
            per_layer["sequence"] += lo["pathogenic_moderate"]
        elif d < th["pvs1_reduce"]:
            criteria.append(
                CriterionAssignment(
                    code="PM2",
                    strength="supporting_context",
                    source_layer="sequence",
                    justification=f"Low splice prediction delta {d:.3f} < {th['pvs1_reduce']} (reduces PVS1 context; prototype mapping)",
                )
            )

    def _apply_protein(
        self,
        bundle: EvidenceBundle,
        cal: dict[str, Any],
        lo: dict[str, float],
        criteria: list[CriterionAssignment],
        per_layer: dict[str, float],
    ) -> None:
        prot = bundle.protein
        if not prot:
            return
        rev = cal["revel"]
        am = cal["alphamissense"]

        if prot.revel_score is not None:
            r = prot.revel_score
            if r >= rev["pathogenic_strong"]:
                criteria.append(
                    CriterionAssignment(
                        code="PP3",
                        strength="Strong",
                        source_layer="protein",
                        justification=f"REVEL {r:.4f} ≥ {rev['pathogenic_strong']}",
                    )
                )
                per_layer["protein"] += lo["pathogenic_strong"]
            elif r >= rev["pathogenic_moderate"]:
                criteria.append(
                    CriterionAssignment(
                        code="PP3",
                        strength="Moderate",
                        source_layer="protein",
                        justification=f"REVEL {r:.4f} ≥ {rev['pathogenic_moderate']}",
                    )
                )
                per_layer["protein"] += lo["pathogenic_moderate"]
            elif r <= rev["benign_strong"]:
                criteria.append(
                    CriterionAssignment(
                        code="BP4",
                        strength="Strong",
                        source_layer="protein",
                        justification=f"REVEL {r:.4f} ≤ {rev['benign_strong']}",
                    )
                )
                per_layer["protein"] += lo["benign_strong"]

        if prot.alphamissense_score is not None:
            a = prot.alphamissense_score
            if a >= am["pathogenic_strong"]:
                criteria.append(
                    CriterionAssignment(
                        code="PP3",
                        strength="Strong",
                        source_layer="protein",
                        justification=f"AlphaMissense {a:.4f} ≥ {am['pathogenic_strong']}",
                    )
                )
                per_layer["protein"] += lo["pathogenic_strong"] * 0.5
            elif a <= am["benign_strong"]:
                criteria.append(
                    CriterionAssignment(
                        code="BP4",
                        strength="Strong",
                        source_layer="protein",
                        justification=f"AlphaMissense {a:.4f} ≤ {am['benign_strong']}",
                    )
                )
                per_layer["protein"] += lo["benign_strong"] * 0.5

    def _apply_population(
        self,
        bundle: EvidenceBundle,
        cal: dict[str, Any],
        lo: dict[str, float],
        criteria: list[CriterionAssignment],
        per_layer: dict[str, float],
    ) -> None:
        pop = bundle.population
        if not pop or pop.gnomad_af is None:
            return
        g = cal["gnomad"]
        af = pop.gnomad_af
        if af > g["ba1_af"]:
            criteria.append(
                CriterionAssignment(
                    code="BA1",
                    strength="Stand-alone",
                    source_layer="population",
                    justification=f"gnomAD AF {af:.4f} > {g['ba1_af']}",
                )
            )
            per_layer["population"] += lo["benign_standalone"]
        elif af > g["bs1_af"]:
            criteria.append(
                CriterionAssignment(
                    code="BS1",
                    strength="Supporting",
                    source_layer="population",
                    justification=f"gnomAD AF {af:.4f} > {g['bs1_af']}",
                )
            )
            per_layer["population"] += lo["benign_supporting"]
        elif af < g["pm2_af"]:
            criteria.append(
                CriterionAssignment(
                    code="PM2",
                    strength="Supporting",
                    source_layer="population",
                    justification=f"gnomAD AF {af:.6f} < {g['pm2_af']} (ancestry-specific in full product)",
                )
            )
            per_layer["population"] += lo["pathogenic_supporting"]
