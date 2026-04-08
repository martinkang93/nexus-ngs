from __future__ import annotations

from typing import Any

import httpx

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


class ClinVarClient:
    """NCBI E-utilities for ClinVar (search + summary)."""

    def __init__(self, client: httpx.AsyncClient | None = None, timeout: float = 30.0):
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def search_clinvar_ids(
        self,
        gene_symbol: str,
        chrom: str | None = None,
        pos: int | None = None,
        hgvs_c: str | None = None,
    ) -> list[str]:
        parts: list[str] = [f"{gene_symbol}[Gene]"]
        if chrom and pos is not None:
            c = chrom.removeprefix("chr")
            parts.append(f"{c}[CHR]")
            parts.append(f"{pos}[SPN]")
        if hgvs_c:
            parts.append(f"{hgvs_c}[HGVS]")
        term = " AND ".join(parts)
        url = f"{EUTILS}/esearch.fcgi"
        params = {"db": "clinvar", "term": term, "retmode": "json", "retmax": 5}
        r = await self._client.get(url, params=params)
        r.raise_for_status()
        data = r.json()
        idlist = data.get("esearchresult", {}).get("idlist", [])
        return [str(i) for i in idlist]

    async def fetch_summaries(self, ids: list[str]) -> list[dict[str, Any]]:
        if not ids:
            return []
        url = f"{EUTILS}/esummary.fcgi"
        params = {"db": "clinvar", "id": ",".join(ids), "retmode": "json"}
        r = await self._client.get(url, params=params)
        r.raise_for_status()
        data = r.json()
        result = data.get("result", {})
        out: list[dict[str, Any]] = []
        for uid in ids:
            rec = result.get(uid)
            if isinstance(rec, dict):
                out.append(rec)
        return out

    @staticmethod
    def review_status_to_stars(review_status: str | None) -> int | None:
        if not review_status:
            return None
        rs = review_status.lower()
        if "practice guideline" in rs:
            return 4
        if "reviewed by expert panel" in rs:
            return 3
        if "multiple submitters" in rs:
            return 2
        if "criteria provided" in rs or "single submitter" in rs:
            return 1
        if "no assertion" in rs:
            return 0
        return None

    async def summarize_for_variant(
        self,
        gene_symbol: str,
        chrom: str | None = None,
        pos: int | None = None,
        hgvs_c: str | None = None,
    ) -> dict[str, Any]:
        ids = await self.search_clinvar_ids(gene_symbol, chrom, pos, hgvs_c)
        if not ids:
            return {"stars": None, "submissions": []}
        summaries = await self.fetch_summaries(ids[:3])
        submissions: list[dict[str, Any]] = []
        stars_max: int | None = None
        for s in summaries:
            title = s.get("title", "")
            desc = s.get("description", "")
            rs = s.get("review_status") or s.get("review_status_summary")
            st = self.review_status_to_stars(str(rs) if rs else None)
            if st is not None:
                stars_max = st if stars_max is None else max(stars_max, st)
            submissions.append(
                {
                    "uid": s.get("uid"),
                    "title": title,
                    "description": desc,
                    "review_status": rs,
                    "stars": st,
                }
            )
        return {"stars": stars_max, "submissions": submissions}
