from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AlphagenomeTrack(BaseModel):
    """Single predicted functional track slice (prototype)."""

    name: str
    value: float | None = None
    cell_type: str | None = None


class SequenceEvidence(BaseModel):
    splice_delta_psi: float | None = None
    alphagenome_tracks: list[AlphagenomeTrack] = Field(default_factory=list)
    cadd_phred: float | None = None
    tissue_mask: dict[str, float] = Field(default_factory=dict)
    surrogate_model: bool = False


class ProteinEvidence(BaseModel):
    alphamissense_score: float | None = None
    revel_score: float | None = None
    ddG_stability: float | None = None
    domain_disruption: str | None = None
    mave_score: float | None = None


class CellularEvidence(BaseModel):
    perturbation_zscore: float | None = None
    relevant_celltypes: list[str] = Field(default_factory=list)
    pathway_disruption: dict[str, Any] = Field(default_factory=dict)
    rna_outlier_pval: float | None = None


class PhenotypeEvidence(BaseModel):
    exomiser_rank: int | None = None
    hpo_similarity: float | None = None
    gestalt_score: float | None = None
    episignature_match: bool | None = None
    mmatch_hits: int | None = None


class PopulationEvidence(BaseModel):
    gnomad_af: float | None = None
    ancestry_af: dict[str, float] = Field(default_factory=dict)
    clinvar_stars: int | None = None
    clinvar_submissions: list[dict[str, Any]] = Field(default_factory=list)
    penetrance_est: float | None = None
    clinvar_cached: bool = False
    clinvar_cache_date: str | None = None
