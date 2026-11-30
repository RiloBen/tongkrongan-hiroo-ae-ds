"""Router Generative AI (AE-2): /ai/insights, /ai/bundling, & /ai/ask."""
from fastapi import APIRouter, Depends, HTTPException

from ae_api.core.security import authorize
from ae_api.schemas.genai import (
    AskRequest,
    AskResponse,
    BundlingRequest,
    BundlingResponse,
    InsightsRequest,
    InsightsResponse,
)
from ae_api.services.ds_client import ServiceUnavailableError
from ae_api.services.genai_service import run_ask, run_bundling, run_insights

router = APIRouter(prefix="/ai", tags=["Generative AI (AE-2)"])


@router.post("/insights", response_model=InsightsResponse, dependencies=[Depends(authorize)])
def insights(req: InsightsRequest) -> dict:
    """Menghasilkan ringkasan insight penjualan & tren untuk Dashboard Owner."""
    try:
        return run_insights(req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/bundling", response_model=BundlingResponse, dependencies=[Depends(authorize)])
def bundling(req: BundlingRequest) -> dict:
    """Menghasilkan rekomendasi paket promo diskon bundling sesuai guardrail ketat."""
    try:
        return run_bundling(req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/ask", response_model=AskResponse, dependencies=[Depends(authorize)])
def ask(req: AskRequest) -> dict:
    """Endpoint single-turn chat untuk Dashboard Owner (dengan topic guardrail & date parser)."""
    try:
        return run_ask(req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
