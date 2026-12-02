"""Pengujian end-to-end API Gen AI (/ai/insights, /ai/bundling, /ai/ask)."""
import json
from fastapi.testclient import TestClient

from ae_api.main import app
from ae_api.services.bundling_guardrail import contains_forbidden_hpp_terms, validate_bundle_pricing

client = TestClient(app)
HEADERS = {"x-service-key": "test-ae-key"}


def _setup_env(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "test-ae-key")
    monkeypatch.setenv("AE_RUNTIME_MODE", "demo_csv")
    monkeypatch.setenv("DS_API_URL", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")


def test_insights_stateless_and_fallback(monkeypatch):
    _setup_env(monkeypatch)
    body = {"start_date": "2026-11-01", "end_date": "2026-11-29"}
    r1 = client.post("/ai/insights", json=body, headers=HEADERS)
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["is_synthetic"] is True
    assert d1["has_data"] is True
    assert d1["generation_mode"] == "fallback_template"
    assert "cached" not in d1
    assert "cooldown_seconds_remaining" not in d1
    assert not contains_forbidden_hpp_terms(d1["executive_summary"])
    assert d1["payments"] == []
    assert {p["method"] for p in d1["payment_reference"]["payments"]} == {"cash", "qris"}
    assert all(p["transactions"] > 0 for p in d1["payment_reference"]["payments"])

    # Panggilan kedua diproses ulang secara stateless (tanpa blokir cache/cooldown)
    r2 = client.post("/ai/insights", json=body, headers=HEADERS)
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["generation_mode"] == "fallback_template"
    assert "cached" not in d2


def test_insights_with_mocked_gemini_and_hpp_guardrail(monkeypatch):
    _setup_env(monkeypatch)

    # 1. Gemini sukses & patuh guardrail (serta menerima payments cash/qris di prompt JSON)
    captured_ctx: dict = {}

    def fake_ok(_sys_prompt, user_prompt, **_kwargs):
        captured_ctx["payload"] = json.loads(user_prompt)
        return {
            "executive_summary": "Total pemasukan simulasi Rp900.000 dari 35 transaksi.",
            "operational_notes": ["Siapkan bahan Es Kopi Susu Hiroo.", "Pantau stok Nasi Ayam Katsu Sambal."],
        }, None

    monkeypatch.setattr("ae_api.services.genai_service.generate_structured_json", fake_ok)
    r_ok = client.post(
        "/ai/insights",
        json={"start_date": "2026-11-29", "end_date": "2026-11-29"},
        headers=HEADERS,
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["generation_mode"] == "llm_gemini"
    assert {p["method"] for p in captured_ctx["payload"]["payment_reference"]["payments"]} == {"cash", "qris"}
    assert {p["method"] for p in r_ok.json()["payment_reference"]["payments"]} == {"cash", "qris"}

    # 2. Gemini mengembalikan kata terlarang 'HPP'/'margin' -> guardrail harus fallback otomatis!

    def fake_bad_hpp(*_args, **_kwargs):
        return {
            "executive_summary": "Menu ini memiliki margin tinggi dan HPP rendah.",
            "operational_notes": ["Fokus ke laba bersih."],
        }, None

    monkeypatch.setattr("ae_api.services.genai_service.generate_structured_json", fake_bad_hpp)
    r_guard = client.post(
        "/ai/insights",
        json={"start_date": "2026-11-29", "end_date": "2026-11-29"},
        headers=HEADERS,
    )
    assert r_guard.status_code == 200
    d_guard = r_guard.json()
    assert d_guard["generation_mode"] == "fallback_template"
    assert not contains_forbidden_hpp_terms(d_guard["executive_summary"])


def test_bundling_endpoint_strict_guardrails(monkeypatch):
    _setup_env(monkeypatch)
    # Mock Gemini mencoba memberi diskon melanggar aturan (> Rp4.000) -> tetap tertolak/terjaga!
    captured_bundling_ctx: dict = {}

    def fake_bad_price(_sys_prompt, user_prompt, **_kwargs):
        captured_bundling_ctx["payload"] = json.loads(user_prompt)
        return {
            "promo_bundling_recommendations": [
                {
                    "bundle_title": "Paket Promo Kopi Katsu",
                    "target_days": ["Sunday", "Monday"],
                    "promo_price_idr": 30000,
                    "strategic_rationale": "Paket menarik untuk meningkatkan volume tanpa margin HPP.",
                }
            ]
        }, None

    monkeypatch.setattr("ae_api.services.genai_service.generate_structured_json", fake_bad_price)
    resp = client.post(
        "/ai/bundling",
        json={"start_date": "2026-11-01", "end_date": "2026-11-29", "max_bundles": 2},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert {p["method"] for p in captured_bundling_ctx["payload"]["payment_reference"]["payments"]} == {"cash", "qris"}
    assert {p["method"] for p in resp.json()["payment_reference"]["payments"]} == {"cash", "qris"}
    recs = resp.json()["promo_bundling_recommendations"]
    assert len(recs) >= 1
    for b in recs:
        hero_p = b["paired_items"][0]["official_price_idr"]
        slow_p = b["paired_items"][1]["official_price_idr"]
        ok, err = validate_bundle_pricing(hero_p, slow_p, b["promo_price_idr"])
        assert ok, err
        assert not contains_forbidden_hpp_terms(b["strategic_rationale"])


def test_ask_endpoint_flows(monkeypatch):
    _setup_env(monkeypatch)

    # 1. Omzet hari ini -> pakai max_date demo (2026-11-29): Rp900.000, 35 transaksi
    r_omz = client.post("/ai/ask", json={"question": "Berapa omzet hari ini?"}, headers=HEADERS)
    assert r_omz.status_code == 200
    d_omz = r_omz.json()
    assert d_omz["status"] == "answered"
    assert d_omz["intent"] == "omzet_harian"
    assert d_omz["period"] == {"start_date": "2026-11-29", "end_date": "2026-11-29"}
    assert "Rp900.000" in d_omz["answer_paragraphs"][0]
    assert {p["method"] for p in d_omz["structured_data"]["payment_reference"]["payments"]} == {"cash", "qris"}

    # 2. Skill chip saran_promo tanpa teks bebas
    r_skill = client.post("/ai/ask", json={"question": "", "skill": "saran_promo"}, headers=HEADERS)
    assert r_skill.status_code == 200
    assert r_skill.json()["intent"] == "saran_promo"
    assert r_skill.json()["status"] == "answered"
    assert {p["method"] for p in r_skill.json()["structured_data"]["payment_reference"]["payments"]} == {"cash", "qris"}

    # 3a. Pertanyaan Tunai & QRIS dijawab dengan referensi payment_reference.csv
    r_pay = client.post("/ai/ask", json={"question": "Rincian tunai dan QRIS hari ini"}, headers=HEADERS)
    assert r_pay.status_code == 200
    assert r_pay.json()["status"] == "answered"
    assert {p["method"] for p in r_pay.json()["structured_data"]["payment_reference"]["payments"]} == {"cash", "qris"}
    assert "Tunai" in r_pay.json()["answer_paragraphs"][1] and "QRIS" in r_pay.json()["answer_paragraphs"][1]

    # 3b. Redirect selisih kas & tutup shift tanpa memanggil LLM
    r_red = client.post("/ai/ask", json={"question": "Selisih kas tutup shift kemarin"}, headers=HEADERS)
    assert r_red.status_code == 200
    assert r_red.json()["status"] == "redirected_to_dashboard"
    assert r_red.json()["llm_called"] is False

    # 4. Out-of-scope tanpa memanggil LLM
    r_oos = client.post("/ai/ask", json={"question": "Resep rahasia mie goreng?"}, headers=HEADERS)
    assert r_oos.status_code == 200
    assert r_oos.json()["status"] == "rejected_out_of_scope"
    assert r_oos.json()["llm_called"] is False

    # 5. Tanggal kalender tidak valid ditolak tanpa LLM
    r_bad_dt = client.post("/ai/ask", json={"question": "Berapa omzet 31-02-2026?"}, headers=HEADERS)
    assert r_bad_dt.status_code == 200
    assert r_bad_dt.json()["status"] == "rejected_out_of_scope"
    assert r_bad_dt.json()["generation_mode"] == "validation_error"
    assert r_bad_dt.json()["llm_called"] is False

    # 6. Input kosong (tanpa question dan tanpa skill) ditolak 422
    r_empty = client.post("/ai/ask", json={"question": "   ", "skill": None}, headers=HEADERS)
    assert r_empty.status_code == 422


def test_analytics_payload_bypass_and_actual_db_503(monkeypatch):
    _setup_env(monkeypatch)
    # 1. Bypass via analytics_payload di mode actual_db tanpa DS_API_URL
    monkeypatch.setenv("AE_RUNTIME_MODE", "actual_db")
    custom_payload = {
        "data_source": "hiroo_actual_db",
        "is_synthetic": False,
        "has_data": True,
        "kpi": {"total_revenue": 500000.0, "total_transactions": 20, "average_order_value": 25000.0, "units_sold": 30, "currency": "IDR"},
        "daily": [{"date": "2026-11-30", "revenue": 500000.0, "transactions": 20, "units_sold": 30}],
        "menus": [
            {"menu_id": 1, "name": "Es Kopi Susu Hiroo", "category": "Kopi", "price": 18000, "units_sold": 20, "revenue": 360000.0},
            {"menu_id": 13, "name": "Nasi Ayam Katsu Sambal", "category": "Makanan", "price": 25000, "units_sold": 10, "revenue": 250000.0},
        ],
        "payments": [
            {"method": "cash", "revenue": 300000.0, "transactions": 12},
            {"method": "qris", "revenue": 200000.0, "transactions": 8},
        ],
    }
    r_ok = client.post(
        "/ai/ask",
        json={"question": "Berapa omzet hari ini?", "analytics_payload": custom_payload},
        headers=HEADERS,
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["is_synthetic"] is False
    assert "Rp500.000" in r_ok.json()["answer_paragraphs"][0]
    assert "Tunai Rp300.000" in r_ok.json()["answer_paragraphs"][1]
    assert {p["method"] for p in r_ok.json()["structured_data"]["payments"]} == {"cash", "qris"}

    # 2. Mode actual_db tanpa analytics_payload dan tanpa DS_API_URL harus gagal 503 (tidak fallback ke dummy!)
    r_503 = client.post(
        "/ai/insights",
        json={"start_date": "2026-11-30", "end_date": "2026-11-30"},
        headers=HEADERS,
    )
    assert r_503.status_code == 503


def test_ask_stateless_and_forwards_question_focus(monkeypatch):
    _setup_env(monkeypatch)
    seen_contexts: list[dict] = []

    def fake_llm(_sys_prompt, user_prompt, **_kwargs):
        ctx = json.loads(user_prompt)
        seen_contexts.append(ctx)
        if "candidates" in ctx:
            return {
                "promo_bundling_recommendations": [
                    {
                        "bundle_title": "Paket Cemilan Sore",
                        "target_days": ["Monday", "Wednesday"],
                        "promo_price_idr": ctx["candidates"][0]["promo_price_idr"],
                        "strategic_rationale": "Fokus mendorong cemilan sore berdasarkan harga jual resmi.",
                    }
                ]
            }, None
        return {
            "executive_summary": f"Menjawab pertanyaan: {ctx.get('owner_question', '-')}",
            "operational_notes": ["Pantau menu sesuai kebutuhan."],
        }, None

    monkeypatch.setattr("ae_api.services.genai_service.generate_structured_json", fake_llm)

    # 1. Dua pertanyaan berbeda pada periode sama -> keduanya dipanggil segar dengan owner_question masing-masing
    r1 = client.post("/ai/ask", json={"question": "Menu paling laris 30 hari terakhir?"}, headers=HEADERS)
    r2 = client.post("/ai/ask", json={"question": "Menu paling sepi 30 hari terakhir?"}, headers=HEADERS)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["llm_called"] is True and r2.json()["llm_called"] is True
    assert "cached" not in r1.json() and "cached" not in r2.json()
    assert seen_contexts[0]["owner_question"] == "Menu paling laris 30 hari terakhir?"
    assert seen_contexts[1]["owner_question"] == "Menu paling sepi 30 hari terakhir?"

    # 2. Skill saran_promo + catatan fokus -> meneruskan owner_question ke bundling LLM
    r3 = client.post(
        "/ai/ask",
        json={"question": "Fokus cemilan sore hari", "skill": "saran_promo"},
        headers=HEADERS,
    )
    assert r3.status_code == 200
    assert r3.json()["intent"] == "saran_promo"
    assert seen_contexts[2]["owner_question"] == "Fokus cemilan sore hari"


def test_demo_payments_match_payment_reference_csv(monkeypatch):
    _setup_env(monkeypatch)
    monkeypatch.setenv("AE_DEMO_DIR", "data/demo_snapshot")
    resp = client.post(
        "/ai/insights",
        json={"start_date": "2026-08-01", "end_date": "2026-11-29"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    by_method = {p["method"]: p for p in resp.json()["payments"]}
    assert by_method["cash"]["revenue"] == 70285000.0
    assert by_method["cash"]["transactions"] == 2374
    assert by_method["qris"]["revenue"] == 56827000.0
    assert by_method["qris"]["transactions"] == 1930
