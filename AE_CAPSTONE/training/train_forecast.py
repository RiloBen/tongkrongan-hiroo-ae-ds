"""
Pipeline Training & Forecasting Penjualan Harian Menu (AE-1).
Menghasilkan artefak:
- models/best_forecast_model.joblib
- models/forecast_latest.json (tervalidasi terhadap contracts/validate_forecast_contract.py)
"""

from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

BASE_DIR = Path(__file__).resolve().parent.parent
DS_DIR = BASE_DIR.parent / "DS_CAPSTONE"
MODELS_DIR = BASE_DIR / "models"

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from contracts.validate_forecast_contract import validate_forecast_payload

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
FEATURE_COLS = [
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
CAT_COLS = ["menu_id", "category"]
NUM_COLS = [col for col in FEATURE_COLS if col not in CAT_COLS]


def load_sources() -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    meta_path = DS_DIR / "data" / "demo" / "metadata.json"
    menu_daily_path = DS_DIR / "outputs" / "demo" / "menu_daily_reference.csv"
    events_path = DS_DIR / "data" / "demo" / "events.csv"
    menus_path = DS_DIR / "data" / "catalog" / "menus.csv"

    ds_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    raw_df = pd.read_csv(menu_daily_path)
    events_df = pd.read_csv(events_path)
    menus_df = pd.read_csv(menus_path)

    if "is_active" in menus_df.columns:
        active_ids = set(menus_df[menus_df["is_active"] == 1]["id"].astype(int))
        raw_df = raw_df[raw_df["menu_id"].isin(active_ids)].copy()

    raw_df["date"] = pd.to_datetime(raw_df["date"])
    raw_df["menu_id"] = raw_df["menu_id"].astype(int)

    if "is_live_music" not in raw_df.columns:
        events_df["date"] = pd.to_datetime(events_df["business_date"])
        raw_df = raw_df.merge(events_df[["date", "is_live_music"]], on="date", how="left")

    raw_df["live_music_feat"] = raw_df["is_live_music"].fillna(-1).astype(int)
    raw_df = raw_df.sort_values(["menu_id", "date"]).reset_index(drop=True)
    return ds_meta, raw_df, menus_df


def build_features(raw_df: pd.DataFrame) -> pd.DataFrame:
    df = raw_df.copy()
    df["day_of_week"] = df["date"].dt.dayofweek
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["day_of_month"] = df["date"].dt.day

    grp = df.groupby("menu_id")["units_sold"]
    df["lag_1"] = grp.shift(1)
    df["lag_7"] = grp.shift(7)
    df["lag_14"] = grp.shift(14)
    df["rolling_mean_7"] = grp.transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    df["rolling_mean_14"] = grp.transform(lambda s: s.shift(1).rolling(14, min_periods=1).mean())
    df["rolling_std_7"] = grp.transform(lambda s: s.shift(1).rolling(7, min_periods=2).std()).fillna(0.0)

    return df.dropna(subset=["lag_1", "lag_7", "lag_14"]).reset_index(drop=True)


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    y_pred_clean = np.clip(y_pred, 0.0, None)
    mae = float(mean_absolute_error(y_true, y_pred_clean))
    rmse = float(root_mean_squared_error(y_true, y_pred_clean))
    denom = float(np.sum(np.abs(y_true)))
    wape = float((np.sum(np.abs(y_true - y_pred_clean)) / denom) * 100.0) if denom > 0 else 0.0
    return {
        "mae_units": round(mae, 4),
        "rmse_units": round(rmse, 4),
        "wape_pct": round(wape, 2),
    }


def make_preprocessor() -> ColumnTransformer:
    return ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), CAT_COLS),
        ("num", StandardScaler(), NUM_COLS),
    ])


def evaluate_and_select_model(feat_df: pd.DataFrame) -> tuple[str, dict]:
    unique_dates = sorted(feat_df["date"].unique())
    cutoff_date = unique_dates[int(len(unique_dates) * 0.8)]

    train_df = feat_df[feat_df["date"] < cutoff_date].copy()
    test_df = feat_df[feat_df["date"] >= cutoff_date].copy()

    X_train, y_train = train_df[FEATURE_COLS], train_df["units_sold"].to_numpy(dtype=float)
    X_test, y_test = test_df[FEATURE_COLS], test_df["units_sold"].to_numpy(dtype=float)

    candidates: dict[str, dict] = {}

    # 1. Baseline
    base_pred = test_df["rolling_mean_7"].to_numpy(dtype=float)
    candidates["7-Day Moving Average (Baseline)"] = {
        "metrics": compute_metrics(y_test, base_pred),
        "pipeline": None,
        "version": "v1.0-baseline",
    }

    # 2. Ridge Regression
    ridge_runs = []
    for alpha in [0.1, 1.0, 10.0, 50.0, 100.0]:
        pipe = Pipeline([("prep", make_preprocessor()), ("model", Ridge(alpha=alpha, random_state=42))])
        pipe.fit(X_train, y_train)
        ridge_runs.append((alpha, pipe, compute_metrics(y_test, pipe.predict(X_test))))
    best_ridge = min(ridge_runs, key=lambda x: x[2]["wape_pct"])
    candidates[f"Ridge Regression (alpha={best_ridge[0]})"] = {
        "metrics": best_ridge[2],
        "pipeline": best_ridge[1],
        "version": "v1.0-ridge",
    }

    # 3. Random Forest
    rf_runs = []
    for n_est in [100, 200]:
        for depth in [4, 6, 10]:
            pipe = Pipeline([
                ("prep", make_preprocessor()),
                ("model", RandomForestRegressor(n_estimators=n_est, max_depth=depth, min_samples_leaf=2, random_state=42, n_jobs=-1)),
            ])
            pipe.fit(X_train, y_train)
            rf_runs.append(((n_est, depth), pipe, compute_metrics(y_test, pipe.predict(X_test))))
    best_rf = min(rf_runs, key=lambda x: x[2]["wape_pct"])
    candidates[f"Random Forest (n={best_rf[0][0]}, depth={best_rf[0][1]})"] = {
        "metrics": best_rf[2],
        "pipeline": best_rf[1],
        "version": "v1.0-rf",
    }

    # 4. XGBoost
    xgb_runs = []
    for n_est in [100, 200]:
        for depth in [3, 5]:
            for lr in [0.03, 0.08]:
                pipe = Pipeline([
                    ("prep", make_preprocessor()),
                    ("model", XGBRegressor(
                        n_estimators=n_est,
                        max_depth=depth,
                        learning_rate=lr,
                        subsample=0.85,
                        colsample_bytree=0.85,
                        objective="reg:squarederror",
                        random_state=42,
                        n_jobs=-1,
                    )),
                ])
                pipe.fit(X_train, y_train)
                xgb_runs.append(((n_est, depth, lr), pipe, compute_metrics(y_test, pipe.predict(X_test))))
    best_xgb = min(xgb_runs, key=lambda x: x[2]["wape_pct"])
    candidates[f"XGBoost (n={best_xgb[0][0]}, depth={best_xgb[0][1]}, lr={best_xgb[0][2]})"] = {
        "metrics": best_xgb[2],
        "pipeline": best_xgb[1],
        "version": "v1.0-xgboost",
    }

    print("=== Hasil Evaluasi Test Set ===")
    for name, info in sorted(candidates.items(), key=lambda item: item[1]["metrics"]["wape_pct"]):
        m = info["metrics"]
        print(f"- {name:<42} | MAE={m['mae_units']:.4f} | RMSE={m['rmse_units']:.4f} | WAPE={m['wape_pct']:.2f}%")

    ml_only = {k: v for k, v in candidates.items() if v["pipeline"] is not None}
    best_name = min(ml_only, key=lambda k: ml_only[k]["metrics"]["wape_pct"])
    return best_name, ml_only[best_name]


def get_menu_metadata(menus_table: pd.DataFrame, menu_id: int) -> dict:
    if isinstance(menu_id, bool) or not isinstance(menu_id, (int, np.integer)) or menu_id <= 0:
        raise ValueError(f"menu_id tidak valid: {menu_id}")
    match = menus_table[menus_table["id"] == int(menu_id)]
    if match.empty:
        raise KeyError(f"menu_id={menu_id} tidak ditemukan di katalog.")
    row = match.iloc[0]
    return {
        "menu_id": int(row["id"]),
        "menu_code": str(row["code"]),
        "menu_name": str(row["name"]),
        "category": str(row["category"]),
        "official_price_idr": int(float(row["price"])),
    }


def generate_forecast_payload(
    raw_df: pd.DataFrame,
    menus_df: pd.DataFrame,
    ds_meta: dict,
    pipeline: Pipeline,
    best_name: str,
    best_info: dict,
    horizon_days: int = 14,
) -> dict:
    last_date = raw_df["date"].max()
    menu_forecasts = []

    for mid in sorted(raw_df["menu_id"].unique().tolist()):
        meta = get_menu_metadata(menus_df, int(mid))
        hist_series = (
            raw_df[raw_df["menu_id"] == mid]
            .sort_values("date")["units_sold"]
            .astype(float)
            .tolist()
        )

        daily_predictions = []
        raw_sum = 0.0

        for step in range(1, horizon_days + 1):
            target_date = last_date + timedelta(days=step)
            dow = target_date.weekday()
            is_wknd = dow >= 5

            row_df = pd.DataFrame([{
                "menu_id": int(mid),
                "category": meta["category"],
                "day_of_week": dow,
                "is_weekend": int(is_wknd),
                "day_of_month": target_date.day,
                "live_music_feat": -1,
                "lag_1": hist_series[-1],
                "lag_7": hist_series[-7],
                "lag_14": hist_series[-14],
                "rolling_mean_7": float(np.mean(hist_series[-7:])),
                "rolling_mean_14": float(np.mean(hist_series[-14:])),
                "rolling_std_7": float(np.std(hist_series[-7:], ddof=1)),
            }])[FEATURE_COLS]

            pred_raw = float(pipeline.predict(row_df)[0])
            if not math.isfinite(pred_raw) or pred_raw < 0.0:
                pred_raw = 0.0

            raw_sum += pred_raw
            hist_series.append(pred_raw)

            daily_predictions.append({
                "date": target_date.strftime("%Y-%m-%d"),
                "day_name": DAY_NAMES[dow],
                "is_weekend": bool(is_wknd),
                "is_live_music": None,
                "predicted_units": round(pred_raw, 2),
            })

        menu_forecasts.append({
            "menu_id": meta["menu_id"],
            "menu_code": meta["menu_code"],
            "menu_name": meta["menu_name"],
            "category": meta["category"],
            "official_price_idr": meta["official_price_idr"],
            "predicted_total_units": round(raw_sum, 1),
            "daily_predictions": daily_predictions,
        })

    is_synth = bool(ds_meta.get("is_synthetic", True))
    return {
        "contract_version": "1.0",
        "generated_at": datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
        "data_source": "synthetic_csv" if is_synth else "production_db",
        "is_synthetic": is_synth,
        "model_meta": {
            "model_name": best_name,
            "model_version": best_info["version"],
            "forecast_horizon_days": horizon_days,
            "evaluation_metrics": best_info["metrics"],
        },
        "menu_forecasts": menu_forecasts,
    }


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    ds_meta, raw_df, menus_df = load_sources()
    feat_df = build_features(raw_df)

    best_name, best_info = evaluate_and_select_model(feat_df)
    print(f"\nModel terbaik terpilih: {best_name}")

    # Retrain pada 100% data historis sebelum inference 14 hari
    final_pipeline = best_info["pipeline"]
    final_pipeline.fit(feat_df[FEATURE_COLS], feat_df["units_sold"].to_numpy(dtype=float))

    model_path = MODELS_DIR / "best_forecast_model.joblib"
    joblib.dump(
        {
            "model_name": best_name,
            "model_version": best_info["version"],
            "feature_cols": FEATURE_COLS,
            "evaluation_metrics": best_info["metrics"],
            "dataset_metadata": ds_meta,
            "pipeline": final_pipeline,
        },
        model_path,
    )

    payload = generate_forecast_payload(
        raw_df=raw_df,
        menus_df=menus_df,
        ds_meta=ds_meta,
        pipeline=final_pipeline,
        best_name=best_name,
        best_info=best_info,
        horizon_days=14,
    )

    json_path = MODELS_DIR / "forecast_latest.json"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    errors = validate_forecast_payload(payload)
    if errors:
        raise ValueError(f"Validasi kontrak gagal: {errors}")

    print(f"Artefak model tersimpan : {model_path}")
    print(f"OK: {json_path.name} valid ({len(payload['menu_forecasts'])} menu, horizon 14 hari).")


if __name__ == "__main__":
    main()