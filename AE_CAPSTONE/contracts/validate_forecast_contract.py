"""Validator kontrak JSON output AE-1 -> AE-2 sesuai PRD_AE.md §6.1."""
import json
import math
import sys
from pathlib import Path

VALID_CATEGORIES = {"Kopi", "Non-Kopi", "Makanan", "Cemilan"}
VALID_DAYS = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}


def validate_forecast_payload(payload: dict) -> list[str]:
    """Kembalikan daftar pesan error (kosong jika payload memenuhi kontrak §6.1)."""
    errors: list[str] = []
    required_top = ["contract_version", "generated_at", "data_source", "is_synthetic", "model_meta", "menu_forecasts"]
    for key in required_top:
        if key not in payload:
            errors.append(f"Field wajib '{key}' tidak ditemukan.")
    if errors:
        return errors

    if not isinstance(payload["is_synthetic"], bool):
        errors.append("'is_synthetic' harus bertipe bool.")

    meta = payload["model_meta"]
    horizon = meta.get("forecast_horizon_days")
    if isinstance(horizon, bool) or not isinstance(horizon, int) or not (1 <= horizon <= 14):
        errors.append("'model_meta.forecast_horizon_days' harus integer 1..14.")

    forecasts = payload["menu_forecasts"]
    if not isinstance(forecasts, list) or not forecasts:
        errors.append("'menu_forecasts' harus berupa list tidak kosong.")
        return errors

    seen_ids: set[int] = set()
    for idx, item in enumerate(forecasts):
        mid = item.get("menu_id")
        if isinstance(mid, bool) or not isinstance(mid, int) or mid <= 0:
            errors.append(f"Item[{idx}]: 'menu_id' harus integer positif dan bukan bool.")
        elif mid in seen_ids:
            errors.append(f"Item[{idx}]: duplikat 'menu_id'={mid}.")
        else:
            seen_ids.add(mid)

        cat = item.get("category")
        if cat not in VALID_CATEGORIES:
            errors.append(f"Item[{idx}]: 'category'='{cat}' di luar {sorted(VALID_CATEGORIES)}.")

        price = item.get("official_price_idr")
        if isinstance(price, bool) or not isinstance(price, (int, float)) or price <= 0:
            errors.append(f"Item[{idx}]: 'official_price_idr' harus angka positif.")

        daily = item.get("daily_predictions")
        if not isinstance(daily, list) or len(daily) == 0:
            errors.append(f"Item[{idx}]: 'daily_predictions' tidak boleh kosong.")
            continue
        if isinstance(horizon, int) and len(daily) != horizon:
            errors.append(f"Item[{idx}]: panjang 'daily_predictions' ({len(daily)}) != forecast_horizon_days ({horizon}).")

        total_daily = 0.0
        for d_idx, row in enumerate(daily):
            if row.get("day_name") not in VALID_DAYS:
                errors.append(f"Item[{idx}].daily[{d_idx}]: 'day_name' tidak valid ({row.get('day_name')}).")
            if not isinstance(row.get("is_weekend"), bool):
                errors.append(f"Item[{idx}].daily[{d_idx}]: 'is_weekend' harus bool.")
            if row.get("is_live_music") is not None and not isinstance(row.get("is_live_music"), bool):
                errors.append(f"Item[{idx}].daily[{d_idx}]: 'is_live_music' harus bool atau null.")
            pu = row.get("predicted_units")
            if isinstance(pu, bool) or not isinstance(pu, (int, float)) or not math.isfinite(pu) or pu < 0:
                errors.append(f"Item[{idx}].daily[{d_idx}]: 'predicted_units' harus angka >= 0 tanpa NaN/Inf.")
            else:
                total_daily += float(pu)

        declared_total = item.get("predicted_total_units")
        if isinstance(declared_total, bool) or not isinstance(declared_total, (int, float)) or not math.isfinite(declared_total):
            errors.append(f"Item[{idx}]: 'predicted_total_units' tidak valid.")
        elif abs(float(declared_total) - total_daily) > 0.25:
            errors.append(
                f"Item[{idx}]: 'predicted_total_units' ({declared_total}) selisih jauh dari jumlah harian ({total_daily:.2f})."
            )
    return errors


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("sample_forecast_output.json")
    data = json.loads(target.read_text(encoding="utf-8"))
    errs = validate_forecast_payload(data)
    if errs:
        print("GAGAL VALIDASI KONTRAK:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print(f"OK: {target.name} valid ({len(data['menu_forecasts'])} menu, horizon {data['model_meta']['forecast_horizon_days']} hari).")
