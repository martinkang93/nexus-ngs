import pytest
from fastapi.testclient import TestClient

from nexus.agents.population import PopulationAgent
from nexus.agents.protein import ProteinAgent
from nexus.agents.sequence import SequenceAgent
from nexus.api.main import app, get_orchestrator
from nexus.fusion.engine import BayesianFusionEngine
from nexus.orchestrator import NexusOrchestrator


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def client_no_population():
    """API client with live sequence + protein agents; population disabled (no external HTTP)."""
    orch = NexusOrchestrator(
        sequence_agent=SequenceAgent(),
        protein_agent=ProteinAgent(),
        population_agent=PopulationAgent(gnomad=None, clinvar=None),
        fusion_engine=BayesianFusionEngine(),
        agent_timeout_s=5.0,
    )
    app.dependency_overrides[get_orchestrator] = lambda: orch
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
