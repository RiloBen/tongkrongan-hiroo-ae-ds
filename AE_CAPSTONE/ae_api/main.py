"""Entrypoint FastAPI gabungan tim AI Engineering (AE-1 + AE-2)."""
from contextlib import asynccontextmanager
from fastapi import FastAPI

from ae_api.core.config import get_settings
from ae_api.routers import forecast, genai
from ae_api.services.ml_service import get_model_status, startup_load_model


@asynccontextmanager
async def lifespan(_app: FastAPI):
    startup_load_model()
    yield


app = FastAPI(
    title="Hiroo POS — AI Engineering API (ae_api)",
    description="REST API untuk Predictive AI (AE-1) & Generative AI Insights/Bundling/Ask (AE-2).",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(forecast.router)
app.include_router(genai.router)


@app.get("/health", tags=["Health"])
def health() -> dict:
    """Pengecekan status server, kesiapan model, dan konfigurasi LLM."""
    settings = get_settings()
    model_status = get_model_status()
    return {
        "status": "ok",
        "model_loaded": model_status["model_loaded"],
        "model_mode": model_status["model_mode"],
        "llm_configured": bool(settings.gemini_api_key),
    }
