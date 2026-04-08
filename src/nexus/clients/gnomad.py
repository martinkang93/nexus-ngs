from __future__ import annotations

from typing import Any

import httpx

GNOMAD_GRAPHQL_URL = "https://gnomad.broadinstitute.org/api/"


class GnomadClient:
    """gnomAD browser GraphQL API (v4 dataset)."""

    def __init__(self, client: httpx.AsyncClient | None = None, timeout: float = 30.0):
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    @staticmethod
    def variant_id(chrom: str, pos: int, ref: str, alt: str, dataset_prefix: str = "gnomad_r4") -> str:
        c = chrom.removeprefix("chr")
        return f"{dataset_prefix}-{c}-{pos}-{ref.upper()}-{alt.upper()}"

    async def fetch_joint_af(self, chrom: str, pos: int, ref: str, alt: str) -> dict[str, Any]:
        """Return joint AF and optional ancestry breakdown from gnomAD."""
        vid = self.variant_id(chrom, pos, ref, alt)
        query = """
        query VariantSummary($variantId: String!, $dataset: DatasetId!) {
          variant(variantId: $variantId, dataset: $dataset) {
            variant_id
            joint {
              ac
              an
              af
              homozygote_count
              fafmax {
                genetic_ancestry_group
                af
              }
            }
            genome {
              ac
              an
              af
            }
          }
        }
        """
        payload = {
            "query": query,
            "variables": {"variantId": vid, "dataset": "gnomad_r4"},
        }
        r = await self._client.post(GNOMAD_GRAPHQL_URL, json=payload)
        r.raise_for_status()
        data = r.json()
        if "errors" in data and data["errors"]:
            raise RuntimeError(data["errors"][0].get("message", str(data["errors"])))
        var = (data.get("data") or {}).get("variant")
        if not var:
            return {"af": None, "ancestry_af": {}, "raw": data}
        joint = var.get("joint") or {}
        genome = var.get("genome") or {}
        af = joint.get("af")
        if af is None:
            af = genome.get("af")
        ancestry: dict[str, float] = {}
        for row in joint.get("fafmax") or []:
            g = row.get("genetic_ancestry_group")
            a = row.get("af")
            if g is not None and a is not None:
                ancestry[str(g)] = float(a)
        return {"af": float(af) if af is not None else None, "ancestry_af": ancestry, "raw": var}
