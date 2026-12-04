"""FastAPI entry point (node 2 of the architecture).

Run locally:
    cd backend && uvicorn app.main:app --reload
Interactive docs: http://localhost:8000/docs
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .cache import Store
from .clients.llm import make_llm
from .clients.openfda import OpenFDAClient
from .clients.rxnorm import RxNormClient, RxNormError
from .config import load_dotenv, load_settings
from .orchestrator import Orchestrator

load_dotenv()
settings = load_settings()
orchestrator = Orchestrator(
    rxnorm=RxNormClient(),
    openfda=OpenFDAClient(settings.openfda_api_key),
    store=Store(settings.database_path, settings.cache_ttl_seconds),
    llm=make_llm(settings.llm_provider, settings.llm_model, settings.gemini_api_key, settings.openai_api_key),
    keep_history=settings.history_enabled,
)

app = FastAPI(title="MedCheck API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class MedicationIn(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="Brand or generic name; typos are tolerated")
    dose_mg: float | None = Field(default=None, gt=0, le=100_000, description="mg per dose")
    frequency_per_day: float | None = Field(default=None, gt=0, le=48, description="doses per day")


class AnalyzeRequest(BaseModel):
    medications: list[MedicationIn] = Field(min_length=1, max_length=15)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "llm": settings.llm_provider, "history": settings.history_enabled}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest) -> dict:
    """Check a medication list for duplicate ingredients, class overlap and dose risks."""
    try:
        return orchestrator.analyze([m.model_dump() for m in req.medications])
    except RxNormError as exc:
        raise HTTPException(status_code=502, detail="The RxNorm service is unavailable. Try again shortly.") from exc


@app.get("/api/history")
def history(limit: int = 20) -> list[dict]:
    """Most recent completed checks, newest first. Disabled (404) on public deployments."""
    if not settings.history_enabled:
        raise HTTPException(status_code=404, detail="History is turned off.")
    return orchestrator.store.recent_history(min(max(limit, 1), 100))
