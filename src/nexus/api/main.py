from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from nexus import __version__
from nexus.agents.population import PopulationAgent
from nexus.agents.protein import ProteinAgent
from nexus.agents.sequence import SequenceAgent
from nexus.clients.clinvar import ClinVarClient
from nexus.clients.gnomad import GnomadClient
from nexus.fusion.engine import BayesianFusionEngine
from nexus.ingest.variant_normalizer import normalize_from_classify_request
from nexus.models.requests import ClassifyRequest
from nexus.models.responses import ClassifyResponse
from nexus.orchestrator import NexusOrchestrator

_http_client: httpx.AsyncClient | None = None
_orchestrator: NexusOrchestrator | None = None


def get_orchestrator() -> NexusOrchestrator:
    if _orchestrator is None:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")
    return _orchestrator


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _http_client, _orchestrator
    timeout = httpx.Timeout(30.0, connect=10.0)
    _http_client = httpx.AsyncClient(timeout=timeout)
    gnomad = GnomadClient(_http_client)
    clinvar = ClinVarClient(_http_client)
    _orchestrator = NexusOrchestrator(
        sequence_agent=SequenceAgent(),
        protein_agent=ProteinAgent(),
        population_agent=PopulationAgent(gnomad=gnomad, clinvar=clinvar),
        fusion_engine=BayesianFusionEngine(),
    )
    yield
    await gnomad.aclose()
    await clinvar.aclose()
    _http_client = None
    _orchestrator = None


app = FastAPI(title="Nexus Prototype", version=__version__, lifespan=lifespan)

_STATIC_DIR = Path(__file__).resolve().parent / "static"
if _STATIC_DIR.is_dir():
    app.mount("/ui", StaticFiles(directory=_STATIC_DIR, html=True), name="ui")


@app.get("/", response_class=HTMLResponse)
async def root():
    return HTMLResponse(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Nexus</title></head>"
        "<body style='font-family:system-ui;margin:2rem'>"
        "<h1>Nexus prototype</h1>"
        "<p><a href='/ui/'>Demo UI</a> — manual classify form</p>"
        "<p><a href='/docs'>OpenAPI docs</a> · <a href='/health'>/health</a></p>"
        "</body></html>"
    )


@app.get("/health")
async def health():
    return {"status": "ok", "version": __version__}


@app.post("/v1/classify", response_model=ClassifyResponse)
@app.post("/classify", response_model=ClassifyResponse, include_in_schema=False)
async def classify(req: ClassifyRequest, orchestrator: NexusOrchestrator = Depends(get_orchestrator)):
    rid = req.request_id or uuid4()
    try:
        bundle, fusion = await orchestrator.classify(req, request_id=rid)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    normalized = normalize_from_classify_request(req)
    return ClassifyResponse(normalized=normalized, bundle=bundle, fusion=fusion)
