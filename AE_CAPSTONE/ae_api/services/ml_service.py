"""Layanan Predictive AI (AE-1): mendukung models/forecast_latest.json (Vercel-safe), .joblib lokal, atau kontrak stub §6.1."""
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

from fastapi import HTTPException

from ae_api.core.config import AE_ROOT, get_settings

_MODEL_STATE: dict[str, Any] = {
    "initialized": False,
    "loaded": False,
    "mode": "contract_stub",
    "artifact": None,
}


def startup_load_model() -> dict[str, Any]:
    """Dipanggil saat startup FastAPI untuk memuat artefak model AE-1 jika sudah tersedia."""
    settings = get_settings()
    latest_json_path: Path = AE_ROOT / "models" / "forecast_latest.json"

    if latest_json_path.exists():
        _MODEL_STATE["loaded"] = True
        _MODEL_STATE["mode"] = "json_artifact"
        _MODEL_STATE["artifact"] = json.loads(latest_json_path.read_text(encoding="utf-8"))
    elif settings.model_path.exists():
        import joblib

        artifact = joblib.load(settings.model_path)
        _MODEL_STATE["loaded"] = True
        _MODEL_STATE["mode"] = "joblib"
        _MODEL_STATE["artifact"] = artifact
    else:
        _MODEL_STATE["loaded"] = False
        _MODEL_STATE["mode"] = "contract_stub"
        _MODEL_STATE["artifact"] = None

    _MODEL_STATE["initialized"] = True
    return {
        "model_loaded": bool(_MODEL_STATE["loaded"]),
        "model_mode": _MODEL_STATE["mode"],
    }


def _ensure_model_loaded() -> None:
    """Memuat artefak model secara otomatis jika belum diinisialisasi oleh lifespan."""
    if not _MODEL_STATE["initialized"]:
        startup_load_model()


def get_model_status() -> dict[str, Any]:
    _ensure_model_loaded()
    return {
        "model_loaded": bool(_MODEL_STATE["loaded"]),
        "model_mode": _MODEL_STATE["mode"],
    }


def _extend_daily_predictions(base_daily: list[dict[str, Any]], horizon_days: int) -> list[dict[str, Any]]:
    if horizon_days <= len(base_daily):
        return [dict(row) for row in base_daily[:horizon_days]]

    extended = [dict(row) for row in base_daily]
    last_dt = date.fromisoformat(base_daily[-1]["date"])
    n_base = len(base_daily)
    for idx in range(n_base, horizon_days):
        last_dt = last_dt + timedelta(days=1)
        template = base_daily[idx % n_base]
        extended.append(
            {
                "date": last_dt.isoformat(),
                "day_name": last_dt.strftime("%A"),
                "is_weekend": last_dt.weekday() >= 5,
                "is_live_music": template.get("is_live_music"),
                "predicted_units": float(template["predicted_units"]),
            }
        )
    return extended


def get_forecast(horizon_days: int = 7, menu_id: Optional[int] = None) -> dict[str, Any]:
    """Mengembalikan prediksi permintaan sesuai kontrak JSON §6.1 dengan validasi ketat."""
    if isinstance(horizon_days, bool) or not isinstance(horizon_days, int) or not (1 <= horizon_days <= 14):
        raise HTTPException(status_code=422, detail="'horizon_days' harus integer antara 1 dan 14.")
    if menu_id is not None:
        if isinstance(menu_id, bool) or not isinstance(menu_id, int) or menu_id <= 0:
            raise HTTPException(status_code=422, detail="'menu_id' harus integer positif dan bukan boolean.")

    _ensure_model_loaded()
    artifact = _MODEL_STATE.get("artifact")
    if isinstance(artifact, dict) and callable(artifact.get("predict_contract")):
        return artifact["predict_contract"](horizon_days=horizon_days, menu_id=menu_id)

    if isinstance(artifact, dict) and "menu_forecasts" in artifact:
        base_payload = json.loads(json.dumps(artifact))
    else:
        settings = get_settings()
        base_payload = json.loads(settings.contract_stub_path.read_text(encoding="utf-8"))

    base_payload["model_meta"]["forecast_horizon_days"] = horizon_days
    menus_out: list[dict[str, Any]] = []

    for item in base_payload["menu_forecasts"]:
        if menu_id is not None and int(item["menu_id"]) != menu_id:
            continue
        daily = _extend_daily_predictions(item["daily_predictions"], horizon_days)
        raw_total = sum(max(0.0, float(d["predicted_units"])) for d in daily)
        menus_out.append(
            {
                **item,
                "predicted_total_units": round(raw_total, 1),
                "daily_predictions": daily,
            }
        )

    if menu_id is not None and not menus_out:
        raise HTTPException(status_code=404, detail=f"Menu ID {menu_id} tidak ditemukan.")

    base_payload["menu_forecasts"] = menus_out
    return base_payload
