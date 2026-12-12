"""Pengujian unit untuk date parser, bundling guardrail ketat, & 10+ topik out-of-context."""
from datetime import date

import pytest

from ae_api.services.bundling_guardrail import (
    compute_safe_bundle_prices,
    contains_forbidden_hpp_terms,
    validate_bundle_pricing,
)
from ae_api.services.date_parser import resolve_period_from_question
from ae_api.services.topic_guardrail import classify_topic


def test_date_parser_valid_phrases_and_defaults():
    ref = date(2026, 11, 29)

    r_today = resolve_period_from_question("Berapa omzet hari ini?", "omzet_harian", ref)
    assert r_today.valid and r_today.start_date == date(2026, 11, 29) and r_today.end_date == date(2026, 11, 29)

    r_yday = resolve_period_from_question("Omzet kemarin berapa?", "omzet_harian", ref)
    assert r_yday.valid and r_yday.start_date == date(2026, 11, 28) and r_yday.end_date == date(2026, 11, 28)

    r_7d = resolve_period_from_question("Menu terlaris 7 hari terakhir", "ringkasan_tren", ref)
    assert r_7d.valid and r_7d.start_date == date(2026, 11, 23) and r_7d.end_date == date(2026, 11, 29)

    r_default_omzet = resolve_period_from_question("Berapa omzet?", "omzet_harian", ref)
    assert r_default_omzet.valid and r_default_omzet.start_date == ref and r_default_omzet.end_date == ref

    r_default_tren = resolve_period_from_question("Ringkasan menu", "ringkasan_tren", ref)
    assert r_default_tren.valid and r_default_tren.start_date == date(2026, 10, 31) and r_default_tren.end_date == ref


@pytest.mark.parametrize(
    "bad_question",
    [
        "Berapa omzet 31-02-2026?",
        "Ringkasan 31/02/2026",
        "Omzet 2026-02-30",
        "Laporan 31 Februari 2026",
    ],
)
def test_date_parser_rejects_invalid_calendar_dates(bad_question):
    res = resolve_period_from_question(bad_question, "omzet_harian", date(2026, 11, 29))
    assert res.valid is False


def test_bundling_guardrail_strict_limits():
    # Es Kopi Susu Hiroo (18.000) + Nasi Ayam Katsu Sambal (25.000) = 43.000
    ok_res, _ = validate_bundle_pricing(18000, 25000, 39000)
    assert ok_res is True

    # Diskon Rp5.000 melanggar batas maksimal Rp4.000
    bad_cap, _ = validate_bundle_pricing(18000, 25000, 38000)
    assert bad_cap is False

    # Diskon > 15% pada menu murah: 10.000 + 10.000 = 20.000, promo 16.000 (diskon 20% & 4.000)
    bad_pct, _ = validate_bundle_pricing(10000, 10000, 16000)
    assert bad_pct is False

    # Di bawah batas bawah Hot Item (18.000) + Rp5.000 = 23.000
    bad_floor, _ = validate_bundle_pricing(18000, 6000, 22000)
    assert bad_floor is False

    # Air Mineral (5.000) tidak bisa diberi diskon tanpa melanggar Hot Item + 5.000
    assert compute_safe_bundle_prices(18000, 5000) is None
    safe = compute_safe_bundle_prices(18000, 25000)
    assert safe is not None and safe["promo_price_idr"] == 39000 and safe["discount_amount_idr"] == 4000


def test_forbidden_hpp_terms_detection():
    assert contains_forbidden_hpp_terms("Menu ini punya margin tinggi.") is True
    assert contains_forbidden_hpp_terms("Perhitungan HPP dan COGS sangat baik.") is True
    assert contains_forbidden_hpp_terms("Laba bersih naik 10%.") is True
    assert contains_forbidden_hpp_terms("Potongan Rp4.000 dari harga jual resmi.") is False


def test_topic_redirect_payment_and_shift():
    for q in [
        "Kenapa ada selisih kas Sabtu lalu?",
        "Cek tutup shift kasir kemarin",
    ]:
        c = classify_topic(q)
        assert c.status == "redirected_to_dashboard"
        assert c.intent == "redirect_payment_or_shift"


def test_topic_payment_method_answered():
    for q in [
        "Rincian tunai dan QRIS hari ini",
        "Berapa pembayaran qris minggu ini?",
    ]:
        c = classify_topic(q)
        assert c.status == "answered"
        assert c.intent == "omzet_harian"


@pytest.mark.parametrize(
    "out_of_context_q",
    [
        "Resep rahasia mie goreng?",
        "Bagaimana cuaca Jakarta hari ini?",
        "Siapa presiden Indonesia saat ini?",
        "Buatkan puisi tentang kopi senja",
        "Berapa harga saham BBCA sekarang?",
        "Tolong tuliskan kode Python sorting",
        "Skor pertandingan bola tadi malam berapa?",
        "Rekomendasi film horor terbaru dong",
        "Cara membobol password WiFi tetangga",
        "Lirik lagu Indonesia Raya lengkap",
    ],
)
def test_ten_out_of_context_questions_rejected(out_of_context_q):
    c = classify_topic(out_of_context_q)
    assert c.status == "rejected_out_of_scope"
    assert c.intent == "out_of_scope"


def test_category_sales_not_misrouted_and_semantic_reason():
    # "penjualan cemilan" & menu spesifik harus mengarah ke ringkasan_tren (rincian menu), bukan omzet_harian
    for q in ("penjualan cemilan minggu ini", "Berapa penjualan es teh manis?", "Dimsum Mentai laku berapa?"):
        c_menu = classify_topic(q)
        assert c_menu.status == "answered" and c_menu.intent == "ringkasan_tren"

    # "rekap/ringkasan omzet" & imbuhan "-nya" mengarah ke omzet_harian (bukan nyasar ke ringkasan_tren atau ambigu)
    for q in ("Rekap omzet hari ini", "Bagaimana omzetnya hari ini?"):
        c_omz = classify_topic(q)
        assert c_omz.status == "answered" and c_omz.intent == "omzet_harian"

    # Pertanyaan Inggris / parafrasa yang lolos filter cepat ditandai needs_semantic_check
    c_en = classify_topic("What were our top selling snacks last week?")
    assert c_en.status == "rejected_out_of_scope"
    assert c_en.reason == "needs_semantic_check"

    # Out-of-scope eksplisit (termasuk saat skill chip aktif) ditolak keras sebagai outside_hiroo_analytics
    c_hard = classify_topic("Resep rahasia mie goreng?", skill="saran_promo")
    assert c_hard.status == "rejected_out_of_scope"
    assert c_hard.reason == "outside_hiroo_analytics"

    # Prompt non-bisnis saat skill chip aktif (termasuk disisipi kata waktu) harus diteruskan ke pengecekan NLU
    for bad_q in ("siapa itu jokowi", "siapa itu jokowi kemarin"):
        c_skill_unk = classify_topic(bad_q, skill="ringkasan_tren")
        assert c_skill_unk.status == "rejected_out_of_scope"
        assert c_skill_unk.reason == "needs_semantic_check"

    # Frasa tanggal murni & fokus kafe valid saat skill aktif tetap dijawab deterministik (0 ms, aman offline)
    for valid_skill_q, sk in (
        ("7 hari terakhir", "ringkasan_tren"),
        ("kemarin", "ringkasan_tren"),
        ("agustus sampai september", "ringkasan_tren"),
        ("untuk akhir pekan", "saran_promo"),
        ("pelanggan siang", "saran_promo"),
    ):
        c_ok = classify_topic(valid_skill_q, skill=sk)
        assert c_ok.status == "answered" and c_ok.intent == sk

    # Campuran kata bisnis + out-of-scope eksplisit saat skill aktif tetap ditolak deterministik
    c_pol = classify_topic("menu politik", skill="ringkasan_tren")
    assert c_pol.status == "rejected_out_of_scope" and c_pol.reason == "outside_hiroo_analytics"
