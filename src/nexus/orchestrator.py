from __future__ import annotations

import asyncio
import time
from uuid import UUID, uuid4

from nexus.agents.population import PopulationAgent
from nexus.agents.protein import ProteinAgent
from nexus.agents.sequence import SequenceAgent
from nexus.audit import append_audit_record
from nexus.fusion.engine import BayesianFusionEngine
from nexus.ingest.variant_normalizer import normalize_from_classify_request
from nexus.models.bundle import EvidenceBundle
from nexus.models.fusion import FusionOutput
from nexus.models.requests import ClassifyRequest


class NexusOrchestrator:
    def __init__(
        self,
        *,
        sequence_agent: SequenceAgent,
        protein_agent: ProteinAgent,
        population_agent: PopulationAgent,
        fusion_engine: BayesianFusionEngine,
        agent_timeout_s: float = 45.0,
    ):
        self._sequence = sequence_agent
        self._protein = protein_agent
        self._population = population_agent
        self._fusion = fusion_engine
        self._timeout = agent_timeout_s

    async def _run_agent(self, name: str, coro):
        t0 = time.perf_counter()
        try:
            out = await asyncio.wait_for(coro, timeout=self._timeout)
            ms = (time.perf_counter() - t0) * 1000.0
            return name, out, ms, None
        except asyncio.TimeoutError:
            ms = (time.perf_counter() - t0) * 1000.0
            return name, None, ms, "timeout"
        except Exception as e:
            ms = (time.perf_counter() - t0) * 1000.0
            return name, None, ms, f"api_error:{type(e).__name__}"

    async def classify(self, req: ClassifyRequest, request_id: UUID | None = None) -> tuple[EvidenceBundle, FusionOutput]:
        rid = request_id or req.request_id or uuid4()
        variant = normalize_from_classify_request(req)

        seq_coro = self._sequence.gather(variant)
        prot_coro = self._protein.gather(variant)
        pop_coro = self._population.gather(variant)

        results = await asyncio.gather(
            self._run_agent("sequence", seq_coro),
            self._run_agent("protein", prot_coro),
            self._run_agent("population", pop_coro),
        )

        missing_flags: list[str] = []
        latency_ms: dict[str, float] = {}
        seq = prot = pop = None

        for name, out, ms, err in results:
            latency_ms[name] = round(ms, 3)
            if err:
                missing_flags.append(f"{name}:{err}")
            elif out is None:
                missing_flags.append(f"{name}:no_data")
            if name == "sequence":
                seq = out
            elif name == "protein":
                prot = out
            elif name == "population":
                pop = out

        bundle = EvidenceBundle(
            variant_id=variant.variant_id,
            sequence=seq,
            protein=prot,
            cellular=None,
            phenotype=None,
            population=pop,
            missing_flags=missing_flags,
            latency_ms=latency_ms,
            request_id=rid,
        )

        fusion = self._fusion.fuse(bundle)

        append_audit_record(
            {
                "event": "classify",
                "request_id": str(rid),
                "variant_id": variant.variant_id,
                "gene": variant.gene_symbol,
                "missing_flags": missing_flags,
                "latency_ms": latency_ms,
                "posterior": fusion.posterior,
                "acmg_class": fusion.acmg_class,
                "insufficient_evidence": fusion.insufficient_evidence,
            }
        )

        return bundle, fusion
