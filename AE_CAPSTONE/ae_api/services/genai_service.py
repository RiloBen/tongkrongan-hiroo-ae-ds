"""Orkestrator fitur Generative AI (/ai/insights, /ai/bundling, /ai/ask) dengan cache, cooldown, & fallback."""
import copy
import json
import time
from datetime import date, datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

from ae_api.core.config import get_settings
from ae_api.schemas.genai import AskRequest, BundlingRequest, InsightsRequest
from ae_api.services import ml_service
from ae_api.services.bundling_guardrail import (
    apply_llm_bundle_enhancements,
    build_deterministic_bundle_candidates,
    contains_forbidden_hpp_terms,
    sanitize_forbidden_text,
)
from ae_api.services.date_parser import resolve_period_from_question
from ae_api.services.ds_client import fetch_analytics_dashboard, get_reference_date
from ae_api.services.llm_client import generate_structured_json
from ae_api.services.topic_guardrail import classify_topic

WIB_TZ = ZoneInfo("Asia/Jakarta")
_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}


def clear_cache() -> None:
    """Membersihkan cache in-memory (berguna untuk isolasi unit test)."""
    _CACHE.clear()


def _now_iso() -> str:
    return datetime.now(WIB_TZ).isoformat(timespec="seconds")


def _fmt_idr(value: float | int) -> str:
    return f"Rp{int(round(value)):,}".replace(",", ".")


def _format_payments_summary(payments: list[dict[str, Any]], period: Optional[dict[str, str]] = None) -> str:
    """Menyusun ringkasan komposisi metode pembayaran Tunai vs QRIS untuk teks fallback/omzet."""
    if not payments:
        return ""
    labels = {"cash": "Tunai", "qris": "QRIS"}
    parts = []
    total_trx = 0
    for p in payments:
        trx = int(p.get("transactions", 0))
        rev = float(p.get("revenue", 0.0))
        total_trx += trx
        method = str(p.get("method", "")).lower()
        parts.append(f"{labels.get(method, method.upper())} {_fmt_idr(rev)} ({trx} transaksi)")
    if total_trx <= 0 and not parts:
        return ""
    if period and period.get("start_date") and period.get("end_date"):
        return f"Referensi pembayaran periode penuh ({period['start_date']} s/d {period['end_date']}): " + ", ".join(parts) + "."
    return "Komposisi pembayaran: " + ", ".join(parts) + "."


def _disclaimer(is_synthetic: bool, bundling: bool = False) -> str:
    sumber = "data sintetis demo (bukan transaksi aktual Hiroo)" if is_synthetic else "data POS aktual Tongkrongan Hiroo"
    if bundling:
        return f"Rekomendasi promo dihitung berdasarkan harga jual resmi dan {sumber}, tanpa klaim HPP/margin."
    return f"Analisis menggunakan {sumber}. Tanpa perhitungan HPP/margin."


def _busiest_and_quietest_days(daily_rows: list[dict[str, Any]]) -> tuple[list[str], str, str]:
    if not daily_rows:
        return ["Friday", "Saturday"], "N/A", "N/A"
    dow_totals: dict[str, list[int]] = {}
    for r in daily_rows:
        day_name = date.fromisoformat(r["date"]).strftime("%A")
        dow_totals.setdefault(day_name, []).append(int(r.get("units_sold", 0)))
    avgs = sorted(
        ((day, sum(vals) / len(vals)) for day, vals in dow_totals.items()),
        key=lambda x: -x[1],
    )
    busiest = avgs[0][0]
    quietest = avgs[-1][0]
    target_days = [quietest, busiest] if quietest != busiest else [busiest]
    return target_days, f"{busiest} (rata-rata {avgs[0][1]:.1f} porsi/hari)", f"{quietest} (rata-rata {avgs[-1][1]:.1f} porsi/hari)"


def _get_cached_entry(cache_key: tuple[Any, ...], force_refresh: bool) -> tuple[Optional[dict[str, Any]], int]:
    settings = get_settings()
    entry = _CACHE.get(cache_key)
    if not entry:
        return None, 0

    elapsed = time.monotonic() - entry["ts"]
    ttl_sec = entry["ttl_sec"] if entry.get("ttl_sec") is not None else settings.cache_ttl_sec
    if elapsed > ttl_sec:
        _CACHE.pop(cache_key, None)
        return None, 0

    cooldown_remaining = max(0, settings.cooldown_sec - int(elapsed))
    if not force_refresh or cooldown_remaining > 0:
        payload = copy.deepcopy(entry["payload"])
        payload["cached"] = True
        payload["cooldown_seconds_remaining"] = cooldown_remaining
        return payload, cooldown_remaining

    return None, 0


def _save_cache_entry(
    cache_key: tuple[Any, ...],
    payload: dict[str, Any],
    ttl_sec: Optional[int] = None,
) -> None:
    if ttl_sec is not None and ttl_sec <= 0:
        _CACHE.pop(cache_key, None)
        return
    _CACHE[cache_key] = {
        "ts": time.monotonic(),
        "ttl_sec": ttl_sec,
        "payload": copy.deepcopy(payload),
    }


def _build_insights_highlights(analytics: dict[str, Any], forecast_payload: dict[str, Any]) -> dict[str, Any]:
    menus = analytics.get("menus", [])
    top_3 = [
        {
            "menu_id": m["menu_id"],
            "menu_name": m["name"],
            "units_sold": int(m["units_sold"]),
            "revenue_idr": float(m["revenue"]),
        }
        for m in menus[:3]
    ]
    slow_3 = [
        {
            "menu_id": m["menu_id"],
            "menu_name": m["name"],
            "units_sold": int(m["units_sold"]),
            "revenue_idr": float(m["revenue"]),
        }
        for m in sorted(menus, key=lambda x: (int(x["units_sold"]), int(x["menu_id"])))[:3]
    ]
    fc_top = [
        {
            "menu_id": f["menu_id"],
            "menu_name": f["menu_name"],
            "predicted_units": float(f["predicted_total_units"]),
        }
        for f in sorted(
            forecast_payload.get("menu_forecasts", []),
            key=lambda x: -float(x["predicted_total_units"]),
        )[:3]
    ]
    return {
        "top_menus": top_3,
        "slow_menus": slow_3,
        "forecast_top_next_7d": fc_top,
    }


def _fallback_insights_text(analytics: dict[str, Any], highlights: dict[str, Any], busiest: str, quietest: str) -> tuple[str, list[str]]:
    kpi = analytics["kpi"]
    top_m = highlights["top_menus"]
    slow_m = highlights["slow_menus"]
    fc_m = highlights["forecast_top_next_7d"]

    top_str = ", ".join(f"{m['menu_name']} ({m['units_sold']} porsi)" for m in top_m[:2]) or "-"
    slow_str = ", ".join(f"{m['menu_name']} ({m['units_sold']} porsi)" for m in slow_m[:2]) or "-"
    fc_str = f"{fc_m[0]['menu_name']} ({fc_m[0]['predicted_units']:.1f} porsi)" if fc_m else "-"
    payments = analytics.get("payments", [])
    pay_ref = analytics.get("payment_reference")
    if payments:
        pay_note = _format_payments_summary(payments)
    elif pay_ref and pay_ref.get("payments"):
        pay_note = _format_payments_summary(pay_ref["payments"], period=pay_ref.get("period"))
    else:
        pay_note = ""

    summary = (
        f"Pada periode {analytics['period']['start_date']} s/d {analytics['period']['end_date']}, "
        f"total pemasukan tercatat {_fmt_idr(kpi['total_revenue'])} dari {kpi['total_transactions']} transaksi "
        f"({kpi['units_sold']} porsi terjual, rata-rata {_fmt_idr(kpi['average_order_value'])}/transaksi). "
        f"Menu terlaris adalah {top_str}, sedangkan menu paling lambat laku adalah {slow_str}."
    )
    notes = [
        f"Proyeksi 7 hari tertinggi pada model ML saat ini: {fc_str}.",
        pay_note or f"Pola trafik harian: puncak di {busiest}, terendah di {quietest}.",
        "Pertimbangkan promo bundling harga jual untuk mendorong menu yang lambat laku tanpa mengasumsikan HPP/margin.",
    ]
    return summary, notes


def run_insights(req: InsightsRequest) -> dict[str, Any]:
    analytics = fetch_analytics_dashboard(req.start_date, req.end_date, req.analytics_payload)
    forecast = ml_service.get_forecast(horizon_days=7)
    model_ver = forecast["model_meta"]["model_version"]
    cache_key = (
        "insights",
        req.start_date.isoformat(),
        req.end_date.isoformat(),
        analytics["data_source"],
        model_ver,
    )

    cached_resp, _ = _get_cached_entry(cache_key, req.force_refresh)
    if cached_resp is not None:
        return cached_resp

    highlights = _build_insights_highlights(analytics, forecast)
    if not analytics["has_data"]:
        resp = {
            "contract_version": "1.0",
            "generated_at": _now_iso(),
            "period": analytics["period"],
            "data_source": analytics["data_source"],
            "is_synthetic": analytics["is_synthetic"],
            "has_data": False,
            "generation_mode": "no_data",
            "cached": False,
            "cooldown_seconds_remaining": 0,
            "data_disclaimer": _disclaimer(analytics["is_synthetic"]),
            "executive_summary": f"Belum ada transaksi valid pada periode {req.start_date.isoformat()} s/d {req.end_date.isoformat()}.",
            "highlights": highlights,
            "payments": analytics.get("payments", []),
            "payment_reference": analytics.get("payment_reference"),
            "operational_notes": ["Pastikan periode tanggal memiliki transaksi berstatus paid sebelum membuat analisis."],
            "fallback_reason": None,
        }
        _save_cache_entry(cache_key, resp)
        return resp

    _, busiest_desc, quietest_desc = _busiest_and_quietest_days(analytics.get("daily", []))
    fb_summary, fb_notes = _fallback_insights_text(analytics, highlights, busiest_desc, quietest_desc)
    payments = analytics.get("payments", [])
    payment_reference = analytics.get("payment_reference")

    llm_ctx: dict[str, Any] = {
        "period": analytics["period"],
        "is_synthetic": analytics["is_synthetic"],
        "kpi": analytics["kpi"],
        "busiest_day": busiest_desc,
        "quietest_day": quietest_desc,
        "highlights": highlights,
    }
    if payments:
        llm_ctx["payments"] = payments
    elif payment_reference:
        llm_ctx["payment_reference"] = payment_reference

    sys_prompt = (
        "Kamu adalah asisten analitik bisnis untuk Owner kafe Tongkrongan Hiroo. "
        "Buat JSON dengan kunci 'executive_summary' (string 2-3 kalimat) dan 'operational_notes' (array 2-3 string singkat). "
        "ATURAN KETAT: (1) Gunakan hanya angka persis dari input JSON (termasuk kpi, highlights, dan payments/payment_reference cash vs qris beserta periode cakupannya), dilarang mengarang angka. "
        "(2) Dilarang menyebut HPP, COGS, margin, atau laba bersih. "
        "(3) Jika is_synthetic=true, sampaikan secara natural bahwa data tersebut masih berupa data simulasi demo "
        "(dilarang menyebut nama field/variabel teknis seperti 'is_synthetic', 'payments', atau 'payment_reference' dalam teks)."
    )
    llm_out, err_reason = generate_structured_json(sys_prompt, json.dumps(llm_ctx, ensure_ascii=False))

    if llm_out and isinstance(llm_out.get("executive_summary"), str):
        raw_sum = llm_out["executive_summary"].strip()
        raw_notes = llm_out.get("operational_notes")
        notes_valid = isinstance(raw_notes, list) and all(isinstance(n, str) and not contains_forbidden_hpp_terms(n) for n in raw_notes)
        if raw_sum and not contains_forbidden_hpp_terms(raw_sum) and notes_valid:
            summary = raw_sum
            notes = [n.strip() for n in raw_notes[:3] if n.strip()] or fb_notes
            gen_mode = "llm_gemini"
            fb_reason = None
        else:
            summary, notes = fb_summary, fb_notes
            gen_mode = "fallback_template"
            fb_reason = "Output LLM melanggar guardrail konten; dialihkan ke ringkasan template."
    else:
        summary, notes = fb_summary, fb_notes
        gen_mode = "fallback_template"
        fb_reason = err_reason

    resp = {
        "contract_version": "1.0",
        "generated_at": _now_iso(),
        "period": analytics["period"],
        "data_source": analytics["data_source"],
        "is_synthetic": analytics["is_synthetic"],
        "has_data": True,
        "generation_mode": gen_mode,
        "cached": False,
        "cooldown_seconds_remaining": 0,
        "data_disclaimer": _disclaimer(analytics["is_synthetic"]),
        "executive_summary": summary,
        "highlights": highlights,
        "payments": payments,
        "payment_reference": payment_reference,
        "operational_notes": notes,
        "fallback_reason": fb_reason,
    }
    cache_ttl = get_settings().cooldown_sec if gen_mode == "fallback_template" else None
    _save_cache_entry(cache_key, resp, ttl_sec=cache_ttl)
    return resp


def run_bundling(req: BundlingRequest) -> dict[str, Any]:
    analytics = fetch_analytics_dashboard(req.start_date, req.end_date, req.analytics_payload)
    cache_key = (
        "bundling",
        req.start_date.isoformat(),
        req.end_date.isoformat(),
        analytics["data_source"],
        req.max_bundles,
    )

    cached_resp, _ = _get_cached_entry(cache_key, req.force_refresh)
    if cached_resp is not None:
        return cached_resp

    if not analytics["has_data"]:
        resp = {
            "contract_version": "1.0",
            "generated_at": _now_iso(),
            "data_source": analytics["data_source"],
            "is_synthetic": analytics["is_synthetic"],
            "generation_mode": "no_data",
            "cached": False,
            "cooldown_seconds_remaining": 0,
            "data_disclaimer": _disclaimer(analytics["is_synthetic"], bundling=True),
            "promo_bundling_recommendations": [],
            "payments": analytics.get("payments", []),
            "payment_reference": analytics.get("payment_reference"),
            "fallback_reason": "Belum ada transaksi valid pada periode terpilih untuk menyusun bundling.",
        }
        _save_cache_entry(cache_key, resp)
        return resp

    target_days, _, _ = _busiest_and_quietest_days(analytics.get("daily", []))
    candidates = build_deterministic_bundle_candidates(analytics["menus"], target_days, max_bundles=req.max_bundles)
    payments = analytics.get("payments", [])
    payment_reference = analytics.get("payment_reference")

    llm_ctx: dict[str, Any] = {
        "period": analytics["period"],
        "is_synthetic": analytics["is_synthetic"],
        "candidates": candidates,
    }
    if payments:
        llm_ctx["payments"] = payments
    elif payment_reference:
        llm_ctx["payment_reference"] = payment_reference

    sys_prompt = (
        "Kamu membantu Owner kafe Tongkrongan Hiroo menyusun copywriting promo bundling. "
        "Kembalikan JSON dengan kunci 'promo_bundling_recommendations' (array objek berurutan sesuai 'candidates') "
        "berisi 'bundle_title', 'target_days', dan 'strategic_rationale' (bahasa Indonesia ringkas dan natural untuk Owner, "
        "dapat memanfaatkan konteks metode pembayaran Tunai/QRIS tanpa menyebut nama field/variabel teknis "
        "seperti 'is_synthetic', 'payments', 'payment_reference', atau 'candidates'). "
        "ATURAN KETAT: Dilarang mengubah harga melebihi aturan diskon (maks 15%, maks Rp4.000, >= Hot Item + Rp5.000) "
        "dan DILARANG menyebut HPP, COGS, margin, atau laba bersih."
    )
    llm_out, err_reason = generate_structured_json(sys_prompt, json.dumps(llm_ctx, ensure_ascii=False))
    final_bundles, llm_used = apply_llm_bundle_enhancements(candidates, llm_out)

    gen_mode = "llm_gemini" if llm_used else "fallback_template"
    fb_reason = None if llm_used else (err_reason or "Menampilkan rekomendasi bundling deterministik berbasis aturan guardrail.")

    resp = {
        "contract_version": "1.0",
        "generated_at": _now_iso(),
        "data_source": analytics["data_source"],
        "is_synthetic": analytics["is_synthetic"],
        "generation_mode": gen_mode,
        "cached": False,
        "cooldown_seconds_remaining": 0,
        "data_disclaimer": _disclaimer(analytics["is_synthetic"], bundling=True),
        "promo_bundling_recommendations": final_bundles,
        "payments": payments,
        "payment_reference": payment_reference,
        "fallback_reason": fb_reason,
    }
    cache_ttl = get_settings().cooldown_sec if gen_mode == "fallback_template" else None
    _save_cache_entry(cache_key, resp, ttl_sec=cache_ttl)
    return resp


def run_ask(req: AskRequest) -> dict[str, Any]:
    """Menangani endpoint single-turn chat /ai/ask sesuai Opsi A Terkurasi."""
    settings = get_settings()
    ref_date = get_reference_date()
    is_synth_default = settings.runtime_mode.startswith("synthetic") or settings.runtime_mode == "demo_csv"
    src_default = "synthetic_csv" if is_synth_default else "hiroo_actual_db"

    # 1. Validasi tanggal kalender dulu (bahkan saat skill aktif)
    date_preview = resolve_period_from_question(
        req.question,
        intent=req.skill or "ringkasan_tren",
        ref_date=ref_date,
        explicit_start=req.start_date,
        explicit_end=req.end_date,
    )
    if not date_preview.valid:
        return {
            "contract_version": "1.0",
            "generated_at": _now_iso(),
            "status": "rejected_out_of_scope",
            "intent": "out_of_scope",
            "period": None,
            "period_resolution_note": date_preview.note,
            "data_source": src_default,
            "is_synthetic": is_synth_default,
            "has_data": False,
            "llm_called": False,
            "generation_mode": "validation_error",
            "cached": False,
            "cooldown_seconds_remaining": 0,
            "answer_paragraphs": [
                date_preview.error_message or "Tanggal kalender pada pertanyaan tidak valid."
            ],
            "structured_data": None,
            "source_label": "Validasi input sistem",
            "data_disclaimer": _disclaimer(is_synth_default),
            "fallback_reason": None,
        }

    # 2. Topic guardrail & intent routing sebelum LLM
    topic = classify_topic(req.question, req.skill)
    if topic.status == "redirected_to_dashboard":
        return {
            "contract_version": "1.0",
            "generated_at": _now_iso(),
            "status": "redirected_to_dashboard",
            "intent": "redirect_payment_or_shift",
            "period": None,
            "period_resolution_note": "Dialihkan ke dashboard utama.",
            "data_source": src_default,
            "is_synthetic": is_synth_default,
            "has_data": True,
            "llm_called": False,
            "generation_mode": "deterministic_redirect",
            "cached": False,
            "cooldown_seconds_remaining": 0,
            "answer_paragraphs": [
                "Rekonsiliasi selisih kas dan rekap tutup shift tidak diproses di chat AI. "
                "Silakan lihat langsung Rekap Shift di halaman Laporan Owner."
            ],
            "structured_data": None,
            "source_label": "Panduan navigasi dashboard",
            "data_disclaimer": _disclaimer(is_synth_default),
            "fallback_reason": None,
        }

    if topic.status == "rejected_out_of_scope":
        msg = (
            "Setiap pertanyaan diproses mandiri tanpa mengingat chat sebelumnya. "
            "Mohon sebutkan topik dan periodenya (mis. 'Menu paling laris 30 hari terakhir?') atau pilih salah satu skill chip."
            if topic.reason == "ambiguous_single_turn"
            else "Pertanyaan tersebut di luar cakupan analisis laporan Tongkrongan Hiroo. "
            "Silakan tanyakan seputar omzet, tren menu, atau saran promo bundling."
        )
        return {
            "contract_version": "1.0",
            "generated_at": _now_iso(),
            "status": "rejected_out_of_scope",
            "intent": "out_of_scope",
            "period": None,
            "period_resolution_note": (
                "Pertanyaan perlu konteks lengkap."
                if topic.reason == "ambiguous_single_turn"
                else "Topik di luar operasional laporan Hiroo."
            ),
            "data_source": src_default,
            "is_synthetic": is_synth_default,
            "has_data": False,
            "llm_called": False,
            "generation_mode": "topic_guardrail",
            "cached": False,
            "cooldown_seconds_remaining": 0,
            "answer_paragraphs": [msg],
            "structured_data": None,
            "source_label": "Aturan topik laporan Hiroo",
            "data_disclaimer": _disclaimer(is_synth_default),
            "fallback_reason": None,
        }

    # 3. Resolusi periode final berdasarkan intent yang pasti (omzet_harian -> 1 hari; tren/promo -> 30 hari)
    date_res = resolve_period_from_question(
        req.question,
        intent=topic.intent,
        ref_date=ref_date,
        explicit_start=req.start_date,
        explicit_end=req.end_date,
    )
    assert date_res.start_date is not None and date_res.end_date is not None

    # 4. Jalankan handler per-topik (cache terpisah per intent & skill)
    if topic.intent == "omzet_harian":
        analytics = fetch_analytics_dashboard(date_res.start_date, date_res.end_date, req.analytics_payload)
        q_lower = (req.question or "").lower()
        asks_payment = any(k in q_lower for k in ("qris", "tunai", "cash", "bayar", "pembayaran"))
        cache_key = (
            "ask_omzet",
            date_res.start_date.isoformat(),
            date_res.end_date.isoformat(),
            analytics["data_source"],
            asks_payment,
        )
        cached_resp, _ = _get_cached_entry(cache_key, req.force_refresh)
        if cached_resp is not None:
            return cached_resp

        kpi = analytics["kpi"]
        payments = analytics.get("payments", [])
        payment_reference = analytics.get("payment_reference")
        if not analytics["has_data"]:
            paragraphs = [
                f"Belum ada transaksi valid tercatat pada periode {date_res.start_date.isoformat()} s/d {date_res.end_date.isoformat()}."
            ]
        else:
            pay_summary = ""
            if payments:
                pay_summary = _format_payments_summary(payments)
            elif payment_reference and payment_reference.get("payments") and asks_payment:
                pay_summary = (
                    _format_payments_summary(payment_reference["payments"], period=payment_reference.get("period"))
                    + " Rincian pembayaran per rentang tanggal spesifik tersedia saat terhubung ke DS API."
                )
            paragraphs = [
                f"Total omzet tercatat sebesar {_fmt_idr(kpi['total_revenue'])} dari {kpi['total_transactions']} transaksi "
                f"({kpi['units_sold']} porsi terjual), dengan rata-rata nilai transaksi sekitar {_fmt_idr(kpi['average_order_value'])}.",
                *([pay_summary] if pay_summary else []),
                "Catatan: data demo ini bersifat sintetis sehingga belum mencerminkan penjualan aktual kafe."
                if analytics["is_synthetic"]
                else "Angka dihitung dari transaksi POS berstatus lunas (paid).",
            ]
        resp = {
            "contract_version": "1.0",
            "generated_at": _now_iso(),
            "status": "answered",
            "intent": "omzet_harian",
            "period": analytics["period"],
            "period_resolution_note": date_res.note,
            "data_source": analytics["data_source"],
            "is_synthetic": analytics["is_synthetic"],
            "has_data": analytics["has_data"],
            "llm_called": False,
            "generation_mode": "deterministic_data",
            "cached": False,
            "cooldown_seconds_remaining": 0,
            "answer_paragraphs": paragraphs,
            "structured_data": {
                "kpi": kpi,
                "payments": payments,
                **({"payment_reference": payment_reference} if payment_reference else {}),
            },
            "source_label": f"{'Data sintetis' if analytics['is_synthetic'] else 'Data POS'} - Template",
            "data_disclaimer": _disclaimer(analytics["is_synthetic"]),
            "fallback_reason": None,
        }
        _save_cache_entry(cache_key, resp)
        return resp

    if topic.intent == "saran_promo":
        b_req = BundlingRequest(
            start_date=date_res.start_date,
            end_date=date_res.end_date,
            max_bundles=2,
            force_refresh=req.force_refresh,
            analytics_payload=req.analytics_payload,
        )
        b_res = run_bundling(b_req)
        recs = b_res["promo_bundling_recommendations"]
        if not recs:
            paragraphs = ["Belum tersedia cukup transaksi pada periode ini untuk menyusun saran paket bundling."]
        else:
            top_b = recs[0]
            p1, p2 = top_b["paired_items"][0], top_b["paired_items"][1]
            paragraphs = [
                f"Rekomendasi paket: \"{top_b['bundle_title']}\" — {p1['menu_name']} ({_fmt_idr(p1['official_price_idr'])}) + "
                f"{p2['menu_name']} ({_fmt_idr(p2['official_price_idr'])}).",
                f"Harga normal {_fmt_idr(top_b['normal_price_idr'])}, diskon {_fmt_idr(top_b['discount_amount_idr'])} "
                f"({top_b['discount_pct']:.1f}%), sehingga harga paket menjadi {_fmt_idr(top_b['promo_price_idr'])} "
                f"(kategori POS: {top_b['fs_category_4enum']}).",
                sanitize_forbidden_text(
                    top_b["strategic_rationale"],
                    "Paket ini memasangkan menu populer dengan menu lambat laku berdasarkan harga jual resmi.",
                ),
            ]
        llm_used = b_res["generation_mode"] == "llm_gemini"
        return {
            "contract_version": "1.0",
            "generated_at": b_res["generated_at"],
            "status": "answered",
            "intent": "saran_promo",
            "period": {"start_date": date_res.start_date.isoformat(), "end_date": date_res.end_date.isoformat()},
            "period_resolution_note": date_res.note,
            "data_source": b_res["data_source"],
            "is_synthetic": b_res["is_synthetic"],
            "has_data": bool(recs),
            "llm_called": llm_used,
            "generation_mode": b_res["generation_mode"],
            "cached": b_res["cached"],
            "cooldown_seconds_remaining": b_res["cooldown_seconds_remaining"],
            "answer_paragraphs": paragraphs,
            "structured_data": {
                "promo_bundling_recommendations": recs,
                "payments": b_res.get("payments", []),
                **({"payment_reference": b_res["payment_reference"]} if b_res.get("payment_reference") else {}),
            },
            "source_label": f"{'Data sintetis' if b_res['is_synthetic'] else 'Data POS'} - "
            + ("Cache" if b_res["cached"] else ("AI" if llm_used else "Template")),
            "data_disclaimer": b_res["data_disclaimer"],
            "fallback_reason": b_res["fallback_reason"],
        }

    # Default: ringkasan_tren
    i_req = InsightsRequest(
        start_date=date_res.start_date,
        end_date=date_res.end_date,
        force_refresh=req.force_refresh,
        analytics_payload=req.analytics_payload,
    )
    i_res = run_insights(i_req)
    paragraphs = [i_res["executive_summary"], *i_res["operational_notes"][:2]]
    llm_used = i_res["generation_mode"] == "llm_gemini"
    return {
        "contract_version": "1.0",
        "generated_at": i_res["generated_at"],
        "status": "answered",
        "intent": "ringkasan_tren",
        "period": i_res["period"],
        "period_resolution_note": date_res.note,
        "data_source": i_res["data_source"],
        "is_synthetic": i_res["is_synthetic"],
        "has_data": i_res["has_data"],
        "llm_called": llm_used,
        "generation_mode": i_res["generation_mode"],
        "cached": i_res["cached"],
        "cooldown_seconds_remaining": i_res["cooldown_seconds_remaining"],
        "answer_paragraphs": paragraphs,
        "structured_data": {
            "highlights": i_res["highlights"],
            "payments": i_res.get("payments", []),
            **({"payment_reference": i_res["payment_reference"]} if i_res.get("payment_reference") else {}),
        },
        "source_label": f"{'Data sintetis' if i_res['is_synthetic'] else 'Data POS'} - "
        + ("Cache" if i_res["cached"] else ("AI" if llm_used else "Template")),
        "data_disclaimer": i_res["data_disclaimer"],
        "fallback_reason": i_res["fallback_reason"],
    }
