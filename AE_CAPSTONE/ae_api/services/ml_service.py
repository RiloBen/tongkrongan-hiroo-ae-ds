"""Layanan Predictive AI (AE-1): Mode 1 demo_csv (json_artifact) & Mode 2 actual_db (.joblib live)."""
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from fastapi import HTTPException

from ae_api.core.config import AE_ROOT, Settings, get_settings
from ae_api.services.ds_client import (
    WIB_TZ,
    ServiceUnavailableError,
    fetch_menu_daily_history,
    get_reference_date,
)

DEFAULT_FEATURE_COLS = [
    "menu_id",
    "category",
    "day_of_week",
    "is_weekend",
    "day_of_month",
    "live_music_feat",
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_std_7",
]
VALID_CATEGORIES = {"Kopi", "Non-Kopi", "Makanan", "Cemilan"}

_MODEL_STATE: dict[str, Any] = {
    "initialized": False,
    "cache_key": None,
    "loaded": False,
    "mode": "contract_stub",
    "artifact": None,
    "error": None,
}


def _cache_key_for(settings: Settings) -> tuple[str, str]:
    mode_group = "demo_csv" if settings.runtime_mode == "demo_csv" else "production_joblib"
    target_path = (
        str(AE_ROOT / "models" / "forecast_latest.json")
        if mode_group == "demo_csv"
        else str(settings.model_path)
    )
    return (mode_group, target_path)


def startup_load_model() -> dict[str, Any]:
    """Memuat artefak sesuai mode: json_artifact pada demo_csv, atau .joblib pada mode production."""
    settings = get_settings()
    key = _cache_key_for(settings)
    _MODEL_STATE["cache_key"] = key
    _MODEL_STATE["error"] = None

    if settings.runtime_mode == "demo_csv":
        latest_json_path: Path = AE_ROOT / "models" / "forecast_latest.json"
        if latest_json_path.exists():
            _MODEL_STATE["loaded"] = True
            _MODEL_STATE["mode"] = "json_artifact"
            _MODEL_STATE["artifact"] = json.loads(latest_json_path.read_text(encoding="utf-8"))
        else:
            _MODEL_STATE["loaded"] = False
            _MODEL_STATE["mode"] = "contract_stub"
            _MODEL_STATE["artifact"] = None
    else:
        # Mode 2 (production): lazy import agar Mode 1 Vercel-safe tidak memuat scikit-learn/joblib
        if not settings.model_path.exists():
            _MODEL_STATE["loaded"] = False
            _MODEL_STATE["mode"] = "joblib_unavailable"
            _MODEL_STATE["artifact"] = None
            _MODEL_STATE["error"] = f"Artefak model .joblib tidak ditemukan: {settings.model_path.name}"
        else:
            try:
                import joblib  # lazy import

                _MODEL_STATE["artifact"] = joblib.load(settings.model_path)
                _MODEL_STATE["loaded"] = True
                _MODEL_STATE["mode"] = "joblib"
            except Exception as exc:
                _MODEL_STATE["loaded"] = False
                _MODEL_STATE["mode"] = "joblib_unavailable"
                _MODEL_STATE["artifact"] = None
                _MODEL_STATE["error"] = f"Gagal memuat model .joblib: {type(exc).__name__}: {exc}"

    _MODEL_STATE["initialized"] = True
    return {
        "model_loaded": bool(_MODEL_STATE["loaded"]),
        "model_mode": _MODEL_STATE["mode"],
    }


def _ensure_model_loaded() -> None:
    """Memuat atau menyinkronkan artefak model bila runtime_mode atau model_path berubah."""
    settings = get_settings()
    expected_key = _cache_key_for(settings)
    if not _MODEL_STATE["initialized"] or _MODEL_STATE.get("cache_key") != expected_key:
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


def _build_menu_targets(
    catalog: dict[int, dict[str, Any]],
    rows: list[dict[str, Any]],
    menu_id_filter: Optional[int],
) -> list[dict[str, Any]]:
    """Menyusun metadata menu aktif dari katalog DS/CSV dan/atau baris transaksi DS API."""
    sales_stats: dict[int, dict[str, Any]] = {}
    for row in rows:
        mid = int(row["menu_id"])
        st = sales_stats.setdefault(
            mid,
            {
                "name": str(row.get("name") or f"Menu #{mid}"),
                "category": str(row.get("category") or "Kopi"),
                "units": 0.0,
                "revenue": 0.0,
            },
        )
        st["units"] += float(row.get("units_sold") or 0.0)
        st["revenue"] += float(row.get("revenue") or 0.0)

    targets: dict[int, dict[str, Any]] = {}
    for mid, info in catalog.items():
        if not info.get("is_active", True) and mid not in sales_stats:
            continue
        raw_cat = str(info.get("category") or "Kopi")
        targets[mid] = {
            "menu_id": mid,
            "menu_code": str(info.get("code") or f"MENU-{mid:02d}"),
            "menu_name": str(info.get("name") or f"Menu #{mid}"),
            "category": raw_cat if raw_cat in VALID_CATEGORIES else "Kopi",
            "official_price_idr": max(1, int(info.get("price") or 0)),
        }

    for mid, st in sales_stats.items():
        if mid in targets:
            continue
        est_price = int(round(st["revenue"] / st["units"])) if st["units"] > 0 else 1
        raw_cat = st["category"]
        targets[mid] = {
            "menu_id": mid,
            "menu_code": f"MENU-{mid:02d}",
            "menu_name": st["name"],
            "category": raw_cat if raw_cat in VALID_CATEGORIES else "Kopi",
            "official_price_idr": max(1, est_price),
        }

    if menu_id_filter is not None:
        if menu_id_filter not in targets:
            raise HTTPException(status_code=404, detail=f"Menu ID {menu_id_filter} tidak ditemukan.")
        return [targets[menu_id_filter]]

    return [targets[mid] for mid in sorted(targets)]


def _predict_from_joblib(
    artifact: dict[str, Any],
    horizon_days: int,
    menu_id: Optional[int],
) -> dict[str, Any]:
    """Menjalankan inferensi .joblib live dengan historis harian dari DS API (lazy import ML libs)."""
    try:
        import math
        import numpy as np
        import pandas as pd
    except ImportError as exc:
        raise ServiceUnavailableError(
            f"Dependensi ML untuk inferensi .joblib belum terpasang di server: {exc}"
        ) from exc

    pipeline = artifact.get("pipeline")
    if pipeline is None:
        raise ServiceUnavailableError("Artefak .joblib tidak memuat objek 'pipeline'.")

    anchor_date = get_reference_date()
    history_payload = fetch_menu_daily_history(end_date=anchor_date, lookback_days=28)
    rows = history_payload["rows"]
    catalog = history_payload["catalog"]

    targets = _build_menu_targets(catalog, rows, menu_id)
    if not targets:
        raise ServiceUnavailableError("Tidak ada menu aktif yang tersedia untuk diprediksi.")

    # Agregasi units_sold per (menu_id, date) agar seri kontinyu sepanjang lookback window (min 14 hari)
    daily_units: dict[tuple[int, date], float] = {}
    for row in rows:
        mid = int(row["menu_id"])
        row_dt = date.fromisoformat(str(row["date"])[:10])
        key = (mid, row_dt)
        daily_units[key] = daily_units.get(key, 0.0) + max(0.0, float(row.get("units_sold") or 0.0))

    lookback_start = anchor_date - timedelta(days=27)
    hist_by_menu: dict[int, list[float]] = {}
    for t in targets:
        mid = t["menu_id"]
        series: list[float] = []
        cursor = lookback_start
        while cursor <= anchor_date:
            series.append(daily_units.get((mid, cursor), 0.0))
            cursor += timedelta(days=1)
        hist_by_menu[mid] = series

    feature_cols = list(artifact.get("feature_cols") or DEFAULT_FEATURE_COLS)
    daily_by_menu: dict[int, list[dict[str, Any]]] = {t["menu_id"]: [] for t in targets}
    raw_sums: dict[int, float] = {t["menu_id"]: 0.0 for t in targets}

    for step in range(1, horizon_days + 1):
        target_date = anchor_date + timedelta(days=step)
        dow = target_date.weekday()
        is_wknd = dow >= 5

        batch_rows = []
        for t in targets:
            hist = hist_by_menu[t["menu_id"]]
            std_7 = float(np.std(hist[-7:], ddof=1)) if len(hist) >= 2 else 0.0
            batch_rows.append(
                {
                    "menu_id": int(t["menu_id"]),
                    "category": t["category"],
                    "day_of_week": dow,
                    "is_weekend": int(is_wknd),
                    "day_of_month": target_date.day,
                    "live_music_feat": -1,
                    "lag_1": hist[-1],
                    "lag_7": hist[-7],
                    "lag_14": hist[-14],
                    "rolling_mean_7": float(np.mean(hist[-7:])),
                    "rolling_mean_14": float(np.mean(hist[-14:])),
                    "rolling_std_7": std_7 if math.isfinite(std_7) else 0.0,
                }
            )

        batch_df = pd.DataFrame(batch_rows)[feature_cols]
        preds = pipeline.predict(batch_df)

        for t, raw_pred in zip(targets, preds):
            mid = t["menu_id"]
            pred_val = float(raw_pred)
            if not math.isfinite(pred_val) or pred_val < 0.0:
                pred_val = 0.0
            raw_sums[mid] += pred_val
            hist_by_menu[mid].append(pred_val)
            daily_by_menu[mid].append(
                {
                    "date": target_date.isoformat(),
                    "day_name": target_date.strftime("%A"),
                    "is_weekend": bool(is_wknd),
                    "is_live_music": None,
                    "predicted_units": round(pred_val, 2),
                }
            )

    menu_forecasts = [
        {
            **t,
            "predicted_total_units": round(raw_sums[t["menu_id"]], 1),
            "daily_predictions": daily_by_menu[t["menu_id"]],
        }
        for t in targets
    ]

    eval_metrics = dict(artifact.get("evaluation_metrics") or {})
    return {
        "contract_version": "1.0",
        "generated_at": datetime.now(WIB_TZ).isoformat(timespec="seconds"),
        "data_source": history_payload["data_source"],
        "is_synthetic": history_payload["is_synthetic"],
        "model_meta": {
            "model_name": str(artifact.get("model_name") or "Ridge Regression (alpha=10.0)"),
            "model_version": str(artifact.get("model_version") or "v1.0-ridge"),
            "forecast_horizon_days": horizon_days,
            "evaluation_metrics": {
                "mae_units": float(eval_metrics.get("mae_units", 0.0)),
                "rmse_units": float(eval_metrics.get("rmse_units", 0.0)),
                "wape_pct": float(eval_metrics.get("wape_pct", 0.0)),
            },
        },
        "menu_forecasts": menu_forecasts,
    }


def get_forecast(horizon_days: int = 7, menu_id: Optional[int] = None) -> dict[str, Any]:
    """Mengembalikan prediksi permintaan sesuai kontrak JSON §6.1 dengan validasi ketat."""
    if isinstance(horizon_days, bool) or not isinstance(horizon_days, int) or not (1 <= horizon_days <= 14):
        raise HTTPException(status_code=422, detail="'horizon_days' harus integer antara 1 dan 14.")
    if menu_id is not None:
        if isinstance(menu_id, bool) or not isinstance(menu_id, int) or menu_id <= 0:
            raise HTTPException(status_code=422, detail="'menu_id' harus integer positif dan bukan boolean.")

    _ensure_model_loaded()
    settings = get_settings()
    artifact = _MODEL_STATE.get("artifact")

    if isinstance(artifact, dict) and callable(artifact.get("predict_contract")):
        return artifact["predict_contract"](horizon_days=horizon_days, menu_id=menu_id)

    # Mode 2 (production): wajib inferensi .joblib via DS API, dilarang diam-diam jatuh ke demo
    if settings.runtime_mode != "demo_csv":
        if _MODEL_STATE.get("mode") != "joblib" or not isinstance(artifact, dict):
            raise ServiceUnavailableError(
                _MODEL_STATE.get("error") or "Model .joblib tidak siap untuk mode production."
            )
        return _predict_from_joblib(artifact, horizon_days=horizon_days, menu_id=menu_id)

    # Mode 1 (demo_csv): json_artifact / fallback contract stub (Vercel-safe)
    if isinstance(artifact, dict) and "menu_forecasts" in artifact:
        base_payload = json.loads(json.dumps(artifact))
    else:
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
