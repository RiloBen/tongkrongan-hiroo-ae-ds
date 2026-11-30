"""Skema Pydantic untuk kontrak ML Forecast (§6.1 & GET /ai/forecast)."""
from typing import Optional
from pydantic import BaseModel, Field


class DailyPrediction(BaseModel):
    date: str
    day_name: str
    is_weekend: bool
    is_live_music: Optional[bool] = None
    predicted_units: float = Field(ge=0.0)


class EvaluationMetrics(BaseModel):
    mae_units: float = Field(ge=0.0)
    rmse_units: float = Field(ge=0.0)
    wape_pct: float = Field(ge=0.0)


class ModelMeta(BaseModel):
    model_name: str
    model_version: str
    forecast_horizon_days: int = Field(ge=1, le=14)
    evaluation_metrics: EvaluationMetrics


class MenuForecast(BaseModel):
    menu_id: int = Field(gt=0)
    menu_code: str = ""
    menu_name: str
    category: str
    official_price_idr: int = Field(gt=0)
    predicted_total_units: float = Field(ge=0.0)
    daily_predictions: list[DailyPrediction]


class ForecastResponse(BaseModel):
    contract_version: str = "1.0"
    generated_at: str
    data_source: str
    is_synthetic: bool
    model_meta: ModelMeta
    menu_forecasts: list[MenuForecast]
