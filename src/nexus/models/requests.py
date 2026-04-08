from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class NormalizedVariant(BaseModel):
    """Interim canonical key until full GA4GH VRS v2 integration."""

    variant_id: str
    assembly: Literal["GRCh38", "GRCh37", "T2T-CHM13"] = "GRCh38"
    chrom: str | None = None
    pos: int | None = None
    ref: str | None = None
    alt: str | None = None
    hgvs_c: str | None = None
    hgvs_p: str | None = None
    gene_symbol: str
    ensembl_transcript: str | None = None


class ClassifyRequest(BaseModel):
    variant: NormalizedVariant
    hpo_terms: list[str] = Field(default_factory=list, description="Optional; reserved for future PhenotypeAgent")
    context: Literal["germline_hereditary", "somatic_tumor", "pharmacogenomic", "population_screening"] = (
        "germline_hereditary"
    )
    request_id: UUID | None = None
