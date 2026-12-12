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

    # 1. Omzet hari ini -> pakai max_date demo (2026-11-29): Rp1.714.000, 53 transaksi
    r_omz = client.post("/ai/ask", json={"question": "Berapa omzet hari ini?"}, headers=HEADERS)
    assert r_omz.status_code == 200
    d_omz = r_omz.json()
    assert d_omz["status"] == "answered"
    assert d_omz["intent"] == "omzet_harian"
    assert d_omz["period"] == {"start_date": "2026-11-29", "end_date": "2026-11-29"}
    assert "Rp1.714.000" in d_omz["answer_paragraphs"][0]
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
    assert by_method["cash"]["revenue"] == 75614000.0
    assert by_method["cash"]["transactions"] == 2494
    assert by_method["qris"]["revenue"] == 60305000.0
    assert by_method["qris"]["transactions"] == 1976


def test_llm_period_extraction_and_validation_fallback(monkeypatch):
    _setup_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-live-key")
    seen_calls: list[dict] = []

    def fake_llm(sys_prompt, user_prompt, **_kwargs):
        ctx = json.loads(user_prompt)
        seen_calls.append({"sys": sys_prompt, "ctx": ctx})
        if "parser periode tanggal" in sys_prompt:
            if "agustus sampai september" in ctx.get("question", "").lower():
                return {
                    "is_in_scope": True,
                    "intent": "ringkasan_tren",
                    "date_mentioned": True,
                    "start_date": "2026-08-01",
                    "end_date": "2026-09-30",
                }, None
            return {
                "is_in_scope": True,
                "intent": "ringkasan_tren",
                "date_mentioned": True,
                "start_date": "2026-12-01",
                "end_date": "2026-08-01",  # terbalik / invalid -> harus fallback
            }, None
        return {
            "executive_summary": "Ringkasan periode Agustus hingga September selesai disusun.",
            "operational_notes": [],
        }, None

    monkeypatch.setattr("ae_api.services.genai_service.generate_structured_json", fake_llm)

    # 1. Frasa natural "agustus sampai september" -> dipakai valid dan all_menus ikut terkirim
    r_ok = client.post(
        "/ai/ask",
        json={"question": "agustus sampai september", "skill": "ringkasan_tren"},
        headers=HEADERS,
    )
    assert r_ok.status_code == 200
    d_ok = r_ok.json()
    assert d_ok["period"] == {"start_date": "2026-08-01", "end_date": "2026-09-30"}
    assert "all_menus" in seen_calls[1]["ctx"]
    assert len(seen_calls[1]["ctx"]["all_menus"]) == 14
    # operational_notes kosong pada pertanyaan berfokus tidak ditimpa template fallback
    assert d_ok["answer_paragraphs"] == ["Ringkasan periode Agustus hingga September selesai disusun."]

    # 2. Keluaran tanggal LLM terbalik -> wajib fallback deterministik 30 hari terakhir (2026-10-31..2026-11-29)
    r_fb = client.post(
        "/ai/ask",
        json={"question": "kuartal ketiga dong", "skill": "ringkasan_tren"},
        headers=HEADERS,
    )
    assert r_fb.status_code == 200
    assert r_fb.json()["period"] == {"start_date": "2026-10-31", "end_date": "2026-11-29"}

    # 3. Query tanpa isyarat waktu (walau GEMINI_API_KEY aktif) tidak boleh memanggil date-parser LLM ganda
    calls_before = len(seen_calls)
    r_dateless = client.post(
        "/ai/ask",
        json={"question": "Fokus menu favorit saja", "skill": "ringkasan_tren"},
        headers=HEADERS,
    )
    assert r_dateless.status_code == 200
    assert len(seen_calls) - calls_before == 1


def test_llm_bundling_catalog_selection_respects_guardrails(monkeypatch):
    _setup_env(monkeypatch)
    seen_bundling_ctx: dict = {}

    def fake_llm(_sys_prompt, user_prompt, **_kwargs):
        ctx = json.loads(user_prompt)
        seen_bundling_ctx.update(ctx)
        menus_by_name = {m["name"]: m["menu_id"] for m in ctx["menus"]}
        return {
            "promo_bundling_recommendations": [
                {
                    # Pasangan Cemilan valid, namun LLM mencoba harga terlalu murah -> dikoreksi Python
                    "paired_menu_ids": [menus_by_name["Kentang Goreng"], menus_by_name["Roti Bakar Cokelat Keju"]],
                    "bundle_title": "Paket Snak Sore Hiroo",
                    "target_days": ["Friday", "Saturday"],
                    "promo_price_idr": 20000,
                    "strategic_rationale": "Cocok untuk pecinta cemilan sore di Tongkrongan Hiroo.",
                },
                {
                    # Memasangkan Air Mineral (5.000) dengan Es Kopi Susu (18.000) -> harus ditolak guardrail Python!
                    "paired_menu_ids": [menus_by_name["Es Kopi Susu Hiroo"], menus_by_name["Air Mineral 600ml"]],
                    "bundle_title": "Paket Tidak Sah",
                    "target_days": ["Monday"],
                    "strategic_rationale": "Harus tertolak karena tidak bisa didiskon sesuai batas bawah.",
                },
            ]
        }, None

    monkeypatch.setattr("ae_api.services.genai_service.generate_structured_json", fake_llm)

    resp = client.post(
        "/ai/ask",
        json={"question": "promo bundling khusus snak", "skill": "saran_promo"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(seen_bundling_ctx["menus"]) == 14
    recs = data["structured_data"]["promo_bundling_recommendations"]
    assert len(recs) == 1
    assert recs[0]["bundle_title"] == "Paket Snak Sore Hiroo"
    assert recs[0]["fs_category_4enum"] == "Cemilan"
    names = {item["menu_name"] for item in recs[0]["paired_items"]}
    assert names == {"Kentang Goreng", "Roti Bakar Cokelat Keju"}
    hero_p = recs[0]["paired_items"][0]["official_price_idr"]
    slow_p = recs[0]["paired_items"][1]["official_price_idr"]
    ok, err = validate_bundle_pricing(hero_p, slow_p, recs[0]["promo_price_idr"])
    assert ok, err


def test_hybrid_guardrail_nlu_fallback_english_and_out_of_scope(monkeypatch):
    _setup_env(monkeypatch)
    # 1. Offline tanpa GEMINI_API_KEY -> English question tetap ditolak deterministik (llm_called=False)
    r_offline = client.post(
        "/ai/ask",
        json={"question": "What were our top selling snacks last week?"},
        headers=HEADERS,
    )
    assert r_offline.status_code == 200
    assert r_offline.json()["status"] == "rejected_out_of_scope"
    assert r_offline.json()["llm_called"] is False

    # 2. Dengan GEMINI_API_KEY -> English/parafrasa & out-of-scope terselubung diarahkan 1x via NLU
    monkeypatch.setenv("GEMINI_API_KEY", "fake-live-key")

    def fake_nlu(sys_prompt, user_prompt, **_kwargs):
        ctx = json.loads(user_prompt)
        q = ctx.get("question", "").lower()
        if "router topik dan parser periode" in sys_prompt:
            if "top selling snacks" in q:
                return {
                    "is_in_scope": True,
                    "intent": "ringkasan_tren",
                    "date_mentioned": True,
                    "start_date": "2026-11-23",
                    "end_date": "2026-11-29",
                }, None
            return {
                "is_in_scope": False,
                "intent": "out_of_scope",
                "date_mentioned": False,
                "start_date": None,
                "end_date": None,
            }, None
        return {
            "executive_summary": "Cemilan terlaris minggu lalu adalah Pisang Goreng Aren dan Kentang Goreng.",
            "operational_notes": [],
        }, None

    monkeypatch.setattr("ae_api.services.genai_service.generate_structured_json", fake_nlu)

    r_en = client.post(
        "/ai/ask",
        json={"question": "What were our top selling snacks last week?"},
        headers=HEADERS,
    )
    assert r_en.status_code == 200
    assert r_en.json()["status"] == "answered"
    assert r_en.json()["intent"] == "ringkasan_tren"
    assert r_en.json()["period"] == {"start_date": "2026-11-23", "end_date": "2026-11-29"}
    assert "Pisang Goreng Aren" in r_en.json()["answer_paragraphs"][0]

    r_hidden_oos = client.post(
        "/ai/ask",
        json={"question": "Rekomendasi sewa ruko di daerah Tebet dong"},
        headers=HEADERS,
    )
    assert r_hidden_oos.status_code == 200
    assert r_hidden_oos.json()["status"] == "rejected_out_of_scope"
    assert r_hidden_oos.json()["llm_called"] is True

    # 3. Skill chip aktif + prompt luar topik terselubung ("siapa itu jokowi") -> harus ditolak rejected_out_of_scope
    for bad_skill_q in ("siapa itu jokowi", "siapa itu jokowi kemarin"):
        r_skill_oos = client.post(
            "/ai/ask",
            json={"question": bad_skill_q, "skill": "ringkasan_tren"},
            headers=HEADERS,
        )
        assert r_skill_oos.status_code == 200
        d_skill_oos = r_skill_oos.json()
        assert d_skill_oos["status"] == "rejected_out_of_scope"
        assert d_skill_oos["intent"] == "out_of_scope"
        assert d_skill_oos["llm_called"] is True
        assert "di luar cakupan analisis laporan Tongkrongan Hiroo" in d_skill_oos["answer_paragraphs"][0]

    # 4. Offline dengan skill + periode ("7 hari terakhir") & skill + fokus ("untuk akhir pekan") tetap berjalan
    monkeypatch.setenv("GEMINI_API_KEY", "")
    r_off_date = client.post(
        "/ai/ask",
        json={"question": "7 hari terakhir", "skill": "ringkasan_tren"},
        headers=HEADERS,
    )
    assert r_off_date.status_code == 200
    assert r_off_date.json()["status"] == "answered"
    assert r_off_date.json()["period"] == {"start_date": "2026-11-23", "end_date": "2026-11-29"}

    r_off_focus = client.post(
        "/ai/ask",
        json={"question": "untuk akhir pekan", "skill": "saran_promo"},
        headers=HEADERS,
    )
    assert r_off_focus.status_code == 200
    assert r_off_focus.json()["status"] == "answered"
    assert r_off_focus.json()["intent"] == "saran_promo"

    r_off_pol = client.post(
        "/ai/ask",
        json={"question": "menu politik", "skill": "ringkasan_tren"},
        headers=HEADERS,
    )
    assert r_off_pol.status_code == 200
    assert r_off_pol.json()["status"] == "rejected_out_of_scope"
    assert r_off_pol.json()["llm_called"] is False
