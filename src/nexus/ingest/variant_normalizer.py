from __future__ import annotations

import re
from typing import TYPE_CHECKING

from nexus.models.requests import ClassifyRequest, NormalizedVariant

if TYPE_CHECKING:
    pass

_VCF_RE = re.compile(
    r"^(?P<chrom>[^\s]+)\s+(?P<pos>\d+)\s+\S+\s+(?P<ref>[ACGTNacgtn]+)\s+(?P<alt>[ACGTNacgtn]+)",
    re.MULTILINE,
)


def _build_variant_id(
    assembly: str,
    gene: str,
    chrom: str | None,
    pos: int | None,
    ref: str | None,
    alt: str | None,
    hgvs_c: str | None,
) -> str:
    if chrom and pos is not None and ref and alt:
        c = chrom.removeprefix("chr")
        return f"{assembly}:{c}:{pos}:{ref.upper()}:{alt.upper()}"
    if hgvs_c:
        return f"{assembly}:{gene}:{hgvs_c}"
    return f"{assembly}:{gene}:unknown"


class VariantNormalizer:
    """Minimal normalization: VCF first column set or HGVS c. + gene."""

    @staticmethod
    def from_vcf_line(line: str, gene_symbol: str, assembly: str = "GRCh38") -> NormalizedVariant:
        line = line.strip()
        if not line or line.startswith("#"):
            raise ValueError("Empty or header VCF line")
        m = _VCF_RE.match(line)
        if not m:
            raise ValueError("VCF line must start with CHROM POS ID REF ALT")
        chrom = m.group("chrom")
        pos = int(m.group("pos"))
        ref = m.group("ref").upper()
        alt = m.group("alt").upper()
        vid = _build_variant_id(assembly, gene_symbol, chrom, pos, ref, alt, None)
        return NormalizedVariant(
            variant_id=vid,
            assembly=assembly,  # type: ignore[arg-type]
            chrom=chrom,
            pos=pos,
            ref=ref,
            alt=alt,
            gene_symbol=gene_symbol,
        )

    @staticmethod
    def from_hgvs(
        gene_symbol: str,
        hgvs_c: str,
        assembly: str = "GRCh38",
        hgvs_p: str | None = None,
        ensembl_transcript: str | None = None,
    ) -> NormalizedVariant:
        hgvs_c = hgvs_c.strip()
        if not hgvs_c:
            raise ValueError("hgvs_c is required")
        vid = _build_variant_id(assembly, gene_symbol, None, None, None, None, hgvs_c)
        return NormalizedVariant(
            variant_id=vid,
            assembly=assembly,  # type: ignore[arg-type]
            hgvs_c=hgvs_c,
            hgvs_p=hgvs_p,
            gene_symbol=gene_symbol,
            ensembl_transcript=ensembl_transcript,
        )


def normalize_from_classify_request(req: ClassifyRequest) -> NormalizedVariant:
    """If request embeds raw strings, normalize; else pass through variant."""
    v = req.variant
    # Already structured
    if v.chrom and v.pos and v.ref and v.alt:
        vid = _build_variant_id(v.assembly, v.gene_symbol, v.chrom, v.pos, v.ref, v.alt, v.hgvs_c)
        if vid != v.variant_id:
            return v.model_copy(update={"variant_id": vid})
        return v
    if v.hgvs_c:
        vid = _build_variant_id(v.assembly, v.gene_symbol, v.chrom, v.pos, v.ref, v.alt, v.hgvs_c)
        return v.model_copy(update={"variant_id": vid})
    return v
