import re

import pytest

from nexus.clients.gnomad import GnomadClient


@pytest.mark.asyncio
async def test_gnomad_client_parses_joint_af(httpx_mock):
    httpx_mock.add_response(
        url="https://gnomad.broadinstitute.org/api/",
        json={
            "data": {
                "variant": {
                    "variant_id": "gnomad_r4-1-12345-G-A",
                    "joint": {"ac": 10, "an": 200000, "af": 0.00005},
                    "genome": {},
                }
            }
        },
    )
    client = GnomadClient()
    try:
        out = await client.fetch_joint_af("1", 12345, "G", "A")
        assert out["af"] == pytest.approx(0.00005)
        assert out["ancestry_af"] == {}
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_clinvar_search_parses_ids(httpx_mock):
    from nexus.clients.clinvar import ClinVarClient

    httpx_mock.add_response(
        url=re.compile(r"https://eutils\.ncbi\.nlm\.nih\.gov/entrez/eutils/esearch\.fcgi.*"),
        json={"esearchresult": {"idlist": ["123", "456"]}},
    )
    httpx_mock.add_response(
        url=re.compile(r"https://eutils\.ncbi\.nlm\.nih\.gov/entrez/eutils/esummary\.fcgi.*"),
        json={
            "result": {
                "123": {
                    "uid": "123",
                    "title": "VCV",
                    "description": "test",
                    "review_status": "criteria provided, multiple submitters, no conflicts",
                }
            }
        },
    )
    c = ClinVarClient()
    try:
        ids = await c.search_clinvar_ids("BRCA1", "17", 43044295, None)
        assert "123" in ids
        summ = await c.fetch_summaries(["123"])
        assert summ and summ[0]["uid"] == "123"
    finally:
        await c.aclose()
