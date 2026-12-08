"""Konektor sumber data DS (analytics_payload body, DS FastAPI, atau demo CSV snapshot)."""
import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional
from zoneinfo import ZoneInfo

import httpx

from ae_api.core.config import get_settings

WIB_TZ = ZoneInfo("Asia/Jakarta")


class ServiceUnavailableError(RuntimeError):
    """Dilempar saat sumber data DS atau database aktual tidak tersedia (HTTP 503)."""


def load_catalog_map() -> dict[int, dict[str, Any]]:
    """Memuat katalog menu dinamis dari CSV katalog DS tanpa hardcode jumlah menu."""
    settings = get_settings()
    catalog: dict[int, dict[str, Any]] = {}
    if not settings.catalog_csv.exists():
        return catalog

    with settings.catalog_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            mid = int(row["id"])
            catalog[mid] = {
                "menu_id": mid,
                "code": (row.get("code") or "").strip(),
                "name": (row.get("name") or "").strip(),
                "category": (row.get("category") or "").strip(),
                "price": int(round(float(row["price"]))),
                "is_available": str(row.get("is_available", "1")).strip() in {"1", "true", "True"},
                "is_active": str(row.get("is_active", "1")).strip() in {"1", "true", "True"},
            }
    return catalog


def get_reference_date() -> date:
    """Mengembalikan tanggal acuan WIB: max_date demo pada mode demo_csv, atau hari ini WIB."""
    settings = get_settings()
    if settings.runtime_mode == "demo_csv" and not settings.ds_api_url:
        daily_csv = settings.demo_dir / "daily_reference.csv"
        if daily_csv.exists():
            max_dt: Optional[date] = None
            with daily_csv.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    dt = date.fromisoformat(row["date"])
                    if max_dt is None or dt > max_dt:
                        max_dt = dt
            if max_dt is not None:
                return max_dt
        kpi_json = settings.demo_dir / "kpi_reference.json"
        if kpi_json.exists():
            data = json.loads(kpi_json.read_text(encoding="utf-8"))
            end_str = data.get("period", {}).get("end_date")
            if end_str:
                return date.fromisoformat(end_str)
    return datetime.now(WIB_TZ).date()


def _normalize_payments(raw_payments: list[dict[str, Any]], default_source: str) -> list[dict[str, Any]]:
    """Menormalisasi daftar ringkasan metode pembayaran (cash, qris, dll.) dalam urutan konsisten."""
    by_method: dict[str, dict[str, Any]] = {}
    for p in raw_payments:
        method = str(p.get("method", "")).strip().lower()
        if not method:
            continue
        by_method[method] = {
            "method": method,
            "revenue": round(float(p.get("revenue", 0.0)), 2),
            "transactions": int(round(float(p.get("transactions", 0)))),
            "data_source": str(p.get("data_source") or default_source),
        }

    ordered: list[dict[str, Any]] = []
    for base_method in ("cash", "qris"):
        ordered.append(
            by_method.pop(
                base_method,
                {
                    "method": base_method,
                    "revenue": 0.0,
                    "transactions": 0,
                    "data_source": default_source,
                },
            )
        )
    for method in sorted(by_method):
        ordered.append(by_method[method])
    return ordered


def _load_demo_payments(
    s_str: str,
    e_str: str,
    demo_dir: Path,
    source_name: str,
) -> tuple[list[dict[str, Any]], Optional[dict[str, Any]]]:
    """Membaca payment_reference.csv; mengisi payments langsung bila periode cocok, dan payment_reference penuh sebagai konteks."""
    pay_csv = demo_dir / "payment_reference.csv"
    if not pay_csv.exists():
        return [], None

    with pay_csv.open("r", encoding="utf-8", newline="") as f:
        ref_payments = _normalize_payments(list(csv.DictReader(f)), source_name)

    kpi_period: Optional[dict[str, str]] = None
    kpi_json = demo_dir / "kpi_reference.json"
    if kpi_json.exists():
        kpi_data = json.loads(kpi_json.read_text(encoding="utf-8"))
        raw_period = kpi_data.get("period")
        if isinstance(raw_period, dict) and raw_period.get("start_date") and raw_period.get("end_date"):
            kpi_period = {
                "start_date": str(raw_period["start_date"]),
                "end_date": str(raw_period["end_date"]),
            }

    ref_bundle = {"period": kpi_period, "payments": ref_payments}
    if kpi_period and kpi_period["start_date"] == s_str and kpi_period["end_date"] == e_str:
        return ref_payments, ref_bundle
    return [], ref_bundle


def _enrich_menus(menus_list: list[dict[str, Any]], catalog: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    enriched = []
    for m in menus_list:
        mid = int(m["menu_id"])
        cat_info = catalog.get(mid, {})
        enriched.append(
            {
                "menu_id": mid,
                "menu_code": m.get("menu_code") or cat_info.get("code", ""),
                "name": m.get("name") or cat_info.get("name", f"Menu #{mid}"),
                "category": m.get("category") or cat_info.get("category", "Kopi"),
                "price": int(round(float(m.get("price") or cat_info.get("price") or 0))),
                "units_sold": int(round(float(m.get("units_sold", 0)))),
                "revenue": float(m.get("revenue", 0.0)),
                "data_source": m.get("data_source", "synthetic_csv"),
            }
        )
    enriched.sort(key=lambda x: (-x["units_sold"], x["menu_id"]))
    return enriched


def _load_demo_csv_dashboard(start_date: date, end_date: date, demo_dir: Path, catalog: dict[int, dict[str, Any]]) -> dict[str, Any]:
    daily_csv = demo_dir / "daily_reference.csv"
    menu_daily_csv = demo_dir / "menu_daily_reference.csv"
    if not daily_csv.exists() or not menu_daily_csv.exists():
        raise ServiceUnavailableError("File demo CSV tidak ditemukan pada direktori DS/snapshot.")

    s_str = start_date.isoformat()
    e_str = end_date.isoformat()

    daily_rows: list[dict[str, Any]] = []
    total_revenue = 0.0
    total_transactions = 0
    total_units = 0
    source_name = "synthetic_csv"

    with daily_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            d_str = row["date"]
            if s_str <= d_str <= e_str:
                rev = float(row["revenue"])
                trx = int(float(row["transactions"]))
                units = int(float(row["units_sold"]))
                source_name = row.get("data_source", source_name)
                total_revenue += rev
                total_transactions += trx
                total_units += units
                daily_rows.append(
                    {
                        "date": d_str,
                        "revenue": rev,
                        "transactions": trx,
                        "units_sold": units,
                        "data_source": source_name,
                    }
                )

    menu_agg: dict[int, dict[str, Any]] = {
        mid: {
            "menu_id": mid,
            "menu_code": info["code"],
            "name": info["name"],
            "category": info["category"],
            "price": info["price"],
            "units_sold": 0,
            "revenue": 0.0,
            "data_source": source_name,
        }
        for mid, info in catalog.items()
    }

    with menu_daily_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            d_str = row["date"]
            if s_str <= d_str <= e_str:
                mid = int(row["menu_id"])
                if mid not in menu_agg:
                    menu_agg[mid] = {
                        "menu_id": mid,
                        "menu_code": "",
                        "name": row["name"],
                        "category": row["category"],
                        "price": 0,
                        "units_sold": 0,
                        "revenue": 0.0,
                        "data_source": row.get("data_source", source_name),
                    }
                menu_agg[mid]["units_sold"] += int(float(row["units_sold"]))
                menu_agg[mid]["revenue"] += float(row["revenue"])

    for m in menu_agg.values():
        if m["price"] <= 0 and m["units_sold"] > 0:
            m["price"] = int(round(m["revenue"] / m["units_sold"]))

    menus_sorted = _enrich_menus(list(menu_agg.values()), catalog)
    payments_sorted, payment_reference = _load_demo_payments(s_str, e_str, demo_dir, source_name)
    aov = round(total_revenue / total_transactions, 2) if total_transactions > 0 else 0.0

    return {
        "data_source": source_name,
        "is_synthetic": source_name.startswith("synthetic"),
        "period": {"start_date": s_str, "end_date": e_str},
        "kpi": {
            "total_revenue": round(total_revenue, 2),
            "total_transactions": total_transactions,
            "average_order_value": aov,
            "units_sold": total_units,
            "currency": "IDR",
        },
        "daily": daily_rows,
        "menus": menus_sorted,
        "payments": payments_sorted,
        "payment_reference": payment_reference,
        "has_data": bool(total_transactions > 0),
    }


def fetch_analytics_dashboard(
    start_date: date,
    end_date: date,
    analytics_payload: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Mengambil data analitik DS dari body payload, live DS FastAPI, atau demo CSV lokal."""
    settings = get_settings()
    catalog = load_catalog_map()

    # 1. Jalur cepat Vercel: caller (Express) mengirim langsung hasil DS API di request body
    if analytics_payload is not None:
        if "kpi" not in analytics_payload or "menus" not in analytics_payload:
            raise ValueError("analytics_payload harus memuat minimal key 'kpi' dan 'menus'.")
        data_source = str(analytics_payload.get("data_source", "hiroo_actual_db"))
        is_synthetic = bool(analytics_payload.get("is_synthetic", data_source.startswith("synthetic")))
        kpi = dict(analytics_payload["kpi"])
        has_data = bool(analytics_payload.get("has_data", kpi.get("total_transactions", 0) > 0))
        return {
            "data_source": data_source,
            "is_synthetic": is_synthetic,
            "period": analytics_payload.get(
                "period",
                {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            ),
            "kpi": kpi,
            "daily": list(analytics_payload.get("daily", [])),
            "menus": _enrich_menus(list(analytics_payload.get("menus", [])), catalog),
            "payments": _normalize_payments(list(analytics_payload.get("payments", [])), data_source),
            "has_data": has_data,
        }

    # 2. Jalur live DS FastAPI (jika DS_API_URL dikonfigurasi)
    if settings.ds_api_url:
        if not settings.ds_api_key:
            raise ServiceUnavailableError("DS_API_KEY belum dikonfigurasi untuk memanggil DS_API_URL.")
        try:
            resp = httpx.get(
                f"{settings.ds_api_url}/analytics/dashboard",
                params={"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
                headers={"x-service-key": settings.ds_api_key},
                timeout=3.5,
            )
            if resp.status_code != 200:
                raise ServiceUnavailableError(f"DS API mengembalikan HTTP {resp.status_code}.")
            payload = resp.json()
            data_source = str(payload.get("data_source", "hiroo_actual_db"))
            payload["menus"] = _enrich_menus(list(payload.get("menus", [])), catalog)
            payload["payments"] = _normalize_payments(list(payload.get("payments", [])), data_source)
            return payload
        except httpx.HTTPError as exc:
            raise ServiceUnavailableError(f"Koneksi ke DS API gagal: {exc}") from exc

    # 3. Mode DB aktual/demo tanpa DS_API_URL dilarang diam-diam fallback ke dummy
    if settings.runtime_mode != "demo_csv":
        raise ServiceUnavailableError(
            f"AE_RUNTIME_MODE='{settings.runtime_mode}' memerlukan DS_API_URL atau analytics_payload."
        )

    return _load_demo_csv_dashboard(start_date, end_date, settings.demo_dir, catalog)


def fetch_menu_daily_history(end_date: date, lookback_days: int = 28) -> dict[str, Any]:
    """Mengambil historis harian per menu dari DS API untuk inferensi .joblib mode production."""
    settings = get_settings()
    if settings.runtime_mode == "demo_csv":
        raise ServiceUnavailableError("fetch_menu_daily_history hanya dipakai pada mode production (non-demo_csv).")
    if not settings.ds_api_url:
        raise ServiceUnavailableError(
            f"AE_RUNTIME_MODE='{settings.runtime_mode}' memerlukan DS_API_URL untuk inferensi .joblib."
        )
    if not settings.ds_api_key:
        raise ServiceUnavailableError("DS_API_KEY belum dikonfigurasi untuk memanggil DS_API_URL.")

    start_date = end_date - timedelta(days=max(1, lookback_days) - 1)
    try:
        resp = httpx.get(
            f"{settings.ds_api_url}/analytics/menu-daily",
            params={"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            headers={"x-service-key": settings.ds_api_key},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        raise ServiceUnavailableError(f"Koneksi ke DS API (/analytics/menu-daily) gagal: {exc}") from exc

    if resp.status_code != 200:
        raise ServiceUnavailableError(f"DS API (/analytics/menu-daily) mengembalikan HTTP {resp.status_code}.")

    payload = resp.json()
    data_source = str(payload.get("data_source") or "hiroo_actual_db")
    is_synthetic = bool(payload.get("is_synthetic", data_source.startswith("synthetic")))
    return {
        "data_source": data_source,
        "is_synthetic": is_synthetic,
        "end_date": end_date,
        "catalog": load_catalog_map(),
        "rows": list(payload.get("rows", [])),
    }
