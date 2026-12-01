"""Skema Pydantic untuk endpoint Generative AI (/ai/insights, /ai/bundling, /ai/ask)."""
from datetime import date
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, model_validator


def _validate_date_span(start_date: date, end_date: date) -> None:
    if end_date < start_date or (end_date - start_date).days > 366:
        raise ValueError("Rentang tanggal harus 1 sampai 367 hari (end_date >= start_date).")


class PeriodRange(BaseModel):
    start_date: str
    end_date: str


class InsightsRequest(BaseModel):
    start_date: date
    end_date: date
    force_refresh: bool = False
    analytics_payload: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def check_dates(self) -> "InsightsRequest":
        _validate_date_span(self.start_date, self.end_date)
        return self


class MenuMetricItem(BaseModel):
    menu_id: int
    menu_name: str
    units_sold: int
    revenue_idr: float


class ForecastTopItem(BaseModel):
    menu_id: int
    menu_name: str
    predicted_units: float


class PaymentMethodItem(BaseModel):
    method: str
    revenue: float
    transactions: int
    data_source: str = "synthetic_csv"


class PaymentReferenceSummary(BaseModel):
    period: Optional[PeriodRange] = None
    payments: list[PaymentMethodItem] = Field(default_factory=list)


class InsightsHighlights(BaseModel):
    top_menus: list[MenuMetricItem] = Field(default_factory=list)
    slow_menus: list[MenuMetricItem] = Field(default_factory=list)
    forecast_top_next_7d: list[ForecastTopItem] = Field(default_factory=list)


class InsightsResponse(BaseModel):
    contract_version: str = "1.0"
    generated_at: str
    period: PeriodRange
    data_source: str
    is_synthetic: bool
    has_data: bool
    generation_mode: str
    cached: bool = False
    cooldown_seconds_remaining: int = 0
    data_disclaimer: str
    executive_summary: str
    highlights: InsightsHighlights
    payments: list[PaymentMethodItem] = Field(default_factory=list)
    payment_reference: Optional[PaymentReferenceSummary] = None
    operational_notes: list[str] = Field(default_factory=list)
    fallback_reason: Optional[str] = None


class BundlingRequest(BaseModel):
    start_date: date
    end_date: date
    max_bundles: int = Field(default=2, ge=1, le=3)
    force_refresh: bool = False
    analytics_payload: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def check_dates(self) -> "BundlingRequest":
        _validate_date_span(self.start_date, self.end_date)
        return self


class PairedItem(BaseModel):
    menu_id: int
    menu_name: str
    official_price_idr: int
    role: Literal["hero", "slow_moving"]


class BundleRecommendation(BaseModel):
    bundle_title: str
    target_days: list[str]
    paired_items: list[PairedItem]
    normal_price_idr: int
    promo_price_idr: int
    discount_amount_idr: int
    discount_pct: float
    fs_category_4enum: Literal["Kopi", "Non-Kopi", "Makanan", "Cemilan"]
    strategic_rationale: str


class BundlingResponse(BaseModel):
    contract_version: str = "1.0"
    generated_at: str
    data_source: str
    is_synthetic: bool
    generation_mode: str
    cached: bool = False
    cooldown_seconds_remaining: int = 0
    data_disclaimer: str
    promo_bundling_recommendations: list[BundleRecommendation] = Field(default_factory=list)
    payments: list[PaymentMethodItem] = Field(default_factory=list)
    payment_reference: Optional[PaymentReferenceSummary] = None
    fallback_reason: Optional[str] = None


class AskRequest(BaseModel):
    question: str = ""
    skill: Optional[Literal["ringkasan_tren", "saran_promo"]] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    force_refresh: bool = False
    analytics_payload: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def check_input(self) -> "AskRequest":
        if not self.question.strip() and self.skill is None:
            raise ValueError("Isi 'question' atau pilih salah satu 'skill' terlebih dahulu.")
        if (self.start_date is None) != (self.end_date is None):
            raise ValueError("'start_date' dan 'end_date' harus diisi berpasangan atau keduanya null.")
        if self.start_date is not None and self.end_date is not None:
            _validate_date_span(self.start_date, self.end_date)
        return self


class AskResponse(BaseModel):
    contract_version: str = "1.0"
    generated_at: str
    status: Literal["answered", "redirected_to_dashboard", "rejected_out_of_scope"]
    intent: Literal[
        "ringkasan_tren",
        "saran_promo",
        "omzet_harian",
        "redirect_payment_or_shift",
        "out_of_scope",
    ]
    period: Optional[PeriodRange] = None
    period_resolution_note: str
    data_source: str
    is_synthetic: bool
    has_data: bool
    llm_called: bool
    generation_mode: str
    cached: bool = False
    cooldown_seconds_remaining: int = 0
    answer_paragraphs: list[str]
    structured_data: Optional[dict[str, Any]] = None
    source_label: str
    data_disclaimer: str
    fallback_reason: Optional[str] = None
