from __future__ import annotations

from datetime import date

from nexus.clients.clinvar import ClinVarClient
from nexus.clients.gnomad import GnomadClient
from nexus.models.evidence import PopulationEvidence
from nexus.models.requests import NormalizedVariant


class PopulationAgent:
    def __init__(
        self,
        gnomad: GnomadClient | None = None,
        clinvar: ClinVarClient | None = None,
    ):
        self._gnomad = gnomad
        self._clinvar = clinvar

    async def gather(self, variant: NormalizedVariant) -> PopulationEvidence | None:
        gnomad_af: float | None = None
        ancestry: dict[str, float] = {}
        clinvar_stars: int | None = None
        submissions: list[dict] = []
        clinvar_cached = False
        clinvar_cache_date: str | None = None

        if self._gnomad and variant.chrom and variant.pos and variant.ref and variant.alt:
            try:
                res = await self._gnomad.fetch_joint_af(
                    variant.chrom, variant.pos, variant.ref, variant.alt
                )
                gnomad_af = res.get("af")
                ancestry = res.get("ancestry_af") or {}
            except Exception:
                gnomad_af = None

        if self._clinvar:
            try:
                cv = await self._clinvar.summarize_for_variant(
                    variant.gene_symbol,
                    variant.chrom,
                    variant.pos,
                    variant.hgvs_c,
                )
                clinvar_stars = cv.get("stars")
                submissions = cv.get("submissions") or []
            except Exception:
                clinvar_cached = True
                clinvar_cache_date = date.today().isoformat()

        if not any([gnomad_af is not None, submissions, clinvar_stars is not None]) and not clinvar_cached:
            return None

        return PopulationEvidence(
            gnomad_af=gnomad_af,
            ancestry_af=ancestry,
            clinvar_stars=clinvar_stars,
            clinvar_submissions=submissions,
            clinvar_cached=clinvar_cached,
            clinvar_cache_date=clinvar_cache_date,
        )
