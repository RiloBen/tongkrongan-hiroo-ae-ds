"""Router Predictive AI (AE-1): GET /ai/forecast."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from ae_api.core.security import authorize
from ae_api.schemas.forecast import ForecastResponse
from ae_api.services import ml_service
from ae_api.services.ds_client import ServiceUnavailableError

router = APIRouter(prefix="/ai", tags=["Predictive AI (AE-1)"])


@router.get("/forecast", response_model=ForecastResponse, dependencies=[Depends(authorize)])
def forecast(
    horizon_days: int = Query(default=7, ge=1, le=14, description="Rentang hari prediksi ke depan (1..14)"),
    menu_id: Optional[int] = Query(default=None, gt=0, description="Filter opsional menu_id positif"),
) -> dict:
    """Mengembalikan prediksi permintaan porsi per menu untuk N hari ke depan."""
    try:
        return ml_service.get_forecast(horizon_days=horizon_days, menu_id=menu_id)
    except ServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
