import pytest

from nexus.ingest.variant_normalizer import VariantNormalizer, normalize_from_classify_request
from nexus.models.requests import ClassifyRequest, NormalizedVariant


def test_from_vcf_line():
    nv = VariantNormalizer.from_vcf_line("1 100 . A G . PASS .", gene_symbol="GEN1")
    assert nv.chrom == "1"
    assert nv.pos == 100
    assert nv.ref == "A"
    assert nv.alt == "G"
    assert nv.variant_id == "GRCh38:1:100:A:G"


def test_from_hgvs():
    nv = VariantNormalizer.from_hgvs("BRCA1", "c.1234A>G")
    assert nv.hgvs_c == "c.1234A>G"
    assert "BRCA1" in nv.variant_id
    assert "c.1234A>G" in nv.variant_id


def test_from_vcf_rejects_header():
    with pytest.raises(ValueError):
        VariantNormalizer.from_vcf_line("#CHROM POS ID REF ALT", gene_symbol="G")


def test_normalize_from_classify_request_updates_variant_id():
    req = ClassifyRequest(
        variant=NormalizedVariant(
            variant_id="ignored",
            gene_symbol="X",
            chrom="2",
            pos=99,
            ref="C",
            alt="T",
        )
    )
    out = normalize_from_classify_request(req)
    assert out.variant_id == "GRCh38:2:99:C:T"
