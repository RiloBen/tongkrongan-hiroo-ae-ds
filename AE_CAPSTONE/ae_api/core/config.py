"""Konfigurasi environment ae_api (selaras lokal & Vercel Serverless)."""
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

AE_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(AE_ROOT / ".env")


def _resolve_existing_dir(env_var: str, candidates: list[Path]) -> Path:
    override = os.getenv(env_var, "").strip()
    if override:
        p = Path(override)
        return p if p.is_absolute() else (AE_ROOT / p)
    for c in candidates:
        if c.exists():
            return c
    return candidates[-1]


def _resolve_file(env_var: str, candidates: list[Path]) -> Path:
    override = os.getenv(env_var, "").strip()
    if override:
        p = Path(override)
        return p if p.is_absolute() else (AE_ROOT / p)
    for c in candidates:
        if c.exists():
            return c
    return candidates[-1]


@dataclass(frozen=True)
class Settings:
    ae_api_key: str
    runtime_mode: str
    gemini_api_key: str
    gemini_model: str
    gemini_timeout_sec: float
    ds_api_url: str
    ds_api_key: str
    demo_dir: Path
    catalog_csv: Path
    model_path: Path
    contract_stub_path: Path


def get_settings() -> Settings:
    """Membaca konfigurasi terbaru dari environment agar ramah pengujian & serverless."""
    ds_outputs_sibling = AE_ROOT.parent / "DS_CAPSTONE" / "outputs" / "demo"
    ds_catalog_sibling = AE_ROOT.parent / "DS_CAPSTONE" / "data" / "catalog" / "menus.csv"
    local_snapshot = AE_ROOT / "data" / "demo_snapshot"

    return Settings(
        ae_api_key=os.getenv("AE_API_KEY", ""),
        runtime_mode=os.getenv("AE_RUNTIME_MODE", "demo_csv").strip().lower(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        gemini_timeout_sec=float((os.getenv("GEMINI_TIMEOUT_SEC") or "").strip() or "6.0"),
        ds_api_url=os.getenv("DS_API_URL", "").strip().rstrip("/"),
        ds_api_key=os.getenv("DS_API_KEY", "").strip(),
        demo_dir=_resolve_existing_dir("AE_DEMO_DIR", [local_snapshot, ds_outputs_sibling]),
        catalog_csv=_resolve_file("AE_CATALOG_CSV", [local_snapshot / "menus.csv", ds_catalog_sibling]),
        model_path=_resolve_file("AE_MODEL_PATH", [AE_ROOT / "models" / "best_forecast_model.joblib"]),
        contract_stub_path=AE_ROOT / "contracts" / "sample_forecast_output.json",
    )
