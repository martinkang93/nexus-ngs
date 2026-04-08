from uuid import UUID, uuid4

import pytest

from nexus.agents.population import PopulationAgent
from nexus.agents.protein import ProteinAgent
from nexus.agents.sequence import SequenceAgent
from nexus.fusion.engine import BayesianFusionEngine
from nexus.models.requests import ClassifyRequest, NormalizedVariant
from nexus.orchestrator import NexusOrchestrator


@pytest.mark.asyncio
async def test_orchestrator_parallel_and_missing_flags():
    orch = NexusOrchestrator(
        sequence_agent=SequenceAgent(),
        protein_agent=ProteinAgent(),
        population_agent=PopulationAgent(gnomad=None, clinvar=None),
        fusion_engine=BayesianFusionEngine(),
        agent_timeout_s=5.0,
    )
    req = ClassifyRequest(
        variant=NormalizedVariant(
            variant_id="x",
            gene_symbol="GENE1",
            chrom="1",
            pos=100,
            ref="A",
            alt="G",
        )
    )
    rid = uuid4()
    bundle, fusion = await orch.classify(req, request_id=rid)
    assert bundle.request_id == rid
    assert bundle.sequence is not None
    assert bundle.protein is not None
    assert bundle.population is None
    assert any("population:no_data" in f for f in bundle.missing_flags)
    assert fusion.insufficient_evidence is False
