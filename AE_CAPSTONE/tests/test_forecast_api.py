"""Pengujian endpoint /health, autentikasi, kontrak JSON, Mode 1 (demo_csv), & Mode 2 (actual_db .joblib live)."""
import ast
import json
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from ae_api.main import app
from ae_api.services import ml_service
from contracts.validate_forecast_contract import validate_forecast_payload

client = TestClient(app)


def test_health_public(monkeypatch):
    monkeypatch.setenv("AE_RUNTIME_MODE", "demo_csv")
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True
    assert body["model_mode"] == "json_artifact"
    assert "llm_configured" in body


def test_forecast_auth_required(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "secret-ae-key")
    assert client.get("/ai/forecast").status_code == 401
    assert client.get("/ai/forecast", headers={"x-service-key": "salah"}).status_code == 401


def test_forecast_valid_and_contract(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "secret-ae-key")
    monkeypatch.setenv("AE_RUNTIME_MODE", "demo_csv")
    resp = client.get("/ai/forecast?horizon_days=7", headers={"x-service-key": "secret-ae-key"})
    assert resp.status_code == 200
    data = resp.json()
    assert validate_forecast_payload(data) == []
    assert data["model_meta"]["model_version"] == "v1.0-ridge"
    assert data["model_meta"]["model_name"] == "Ridge Regression (alpha=10.0)"
    assert len(data["menu_forecasts"]) == 14


def test_forecast_filter_menu_and_horizon_14(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "secret-ae-key")
    monkeypatch.setenv("AE_RUNTIME_MODE", "demo_csv")
    resp = client.get("/ai/forecast?horizon_days=14&menu_id=1", headers={"x-service-key": "secret-ae-key"})
    assert resp.status_code == 200
    data = resp.json()
    assert validate_forecast_payload(data) == []
    assert len(data["menu_forecasts"]) == 1
    assert data["menu_forecasts"][0]["menu_id"] == 1
    assert len(data["menu_forecasts"][0]["daily_predictions"]) == 14


def test_forecast_rejects_bool_and_invalid_params(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "secret-ae-key")
    monkeypatch.setenv("AE_RUNTIME_MODE", "demo_csv")
    # Query string bool ditolak FastAPI (422)
    assert client.get("/ai/forecast?menu_id=true", headers={"x-service-key": "secret-ae-key"}).status_code == 422
    assert client.get("/ai/forecast?horizon_days=20", headers={"x-service-key": "secret-ae-key"}).status_code == 422
    assert client.get("/ai/forecast?menu_id=999", headers={"x-service-key": "secret-ae-key"}).status_code == 404

    # Pemanggilan fungsi internal dengan bool Python juga wajib ditolak 422
    try:
        ml_service.get_forecast(horizon_days=7, menu_id=True)
        assert False, "Seharusnya menolak menu_id=True"
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 422


def test_sample_contract_file_valid():
    sample_path = Path(__file__).resolve().parents[1] / "contracts" / "sample_forecast_output.json"
    data = json.loads(sample_path.read_text(encoding="utf-8"))
    assert validate_forecast_payload(data) == []


def test_ml_service_has_no_top_level_heavy_ml_imports():
    """Menjaga Mode 1 (Vercel-safe) bebas dari import joblib/pandas/numpy di level modul."""
    ml_path = Path(__file__).resolve().parents[1] / "ae_api" / "services" / "ml_service.py"
    tree = ast.parse(ml_path.read_text(encoding="utf-8"))
    top_modules: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top_modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_modules.add(node.module.split(".")[0])
    assert {"joblib", "pandas", "numpy", "sklearn"}.isdisjoint(top_modules)


def test_forecast_actual_db_live_joblib_and_503_guard(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "secret-ae-key")
    monkeypatch.setenv("AE_RUNTIME_MODE", "actual_db")
    monkeypatch.setenv("DS_API_URL", "")
    monkeypatch.setenv("DS_API_KEY", "")

    # 1. Status health di actual_db memuat .joblib secara langsung
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["model_loaded"] is True
    assert health.json()["model_mode"] == "joblib"

    # 2. Tanpa DS_API_URL di actual_db -> wajib gagal 503 (dilarang jatuh ke forecast_latest.json)
    r_no_ds = client.get("/ai/forecast?horizon_days=7", headers={"x-service-key": "secret-ae-key"})
    assert r_no_ds.status_code == 503

    # 3. Mock DS API /analytics/menu-daily dengan historis sparse (< 14 hari) -> inferensi .joblib sukses
    monkeypatch.setenv("DS_API_URL", "http://mock-ds:8000")
    monkeypatch.setenv("DS_API_KEY", "secret-ds-key")
    from datetime import datetime

    today_wib = datetime.now(ZoneInfo("Asia/Jakarta")).date()
    sparse_rows = [
        {
            "date": (today_wib - timedelta(days=2)).isoformat(),
            "menu_id": 1,
            "name": "Es Kopi Susu Hiroo",
            "category": "Kopi",
            "units_sold": 12,
            "revenue": 216000.0,
            "data_source": "hiroo_actual_db",
            "is_live_music": None,
        },
        {
            "date": (today_wib - timedelta(days=1)).isoformat(),
            "menu_id": 13,
            "name": "Nasi Ayam Katsu Sambal",
            "category": "Makanan",
            "units_sold": 5,
            "revenue": 125000.0,
            "data_source": "hiroo_actual_db",
            "is_live_music": None,
        },
    ]

    class FakeResp:
        status_code = 200

        def json(self):
            return {
                "data_source": "hiroo_actual_db",
                "is_synthetic": False,
                "period": {
                    "start_date": (today_wib - timedelta(days=27)).isoformat(),
                    "end_date": today_wib.isoformat(),
                },
                "rows": sparse_rows,
            }

    captured = {}

    def fake_get(url, params=None, headers=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        captured["headers"] = headers
        return FakeResp()

    monkeypatch.setattr("ae_api.services.ds_client.httpx.get", fake_get)

    r_live = client.get("/ai/forecast?horizon_days=14", headers={"x-service-key": "secret-ae-key"})
    assert r_live.status_code == 200
    data = r_live.json()
    assert captured["url"] == "http://mock-ds:8000/analytics/menu-daily"
    assert captured["headers"] == {"x-service-key": "secret-ds-key"}
    assert validate_forecast_payload(data) == []
    assert data["data_source"] == "hiroo_actual_db"
    assert data["is_synthetic"] is False
    assert data["model_meta"]["model_version"] == "v1.0-ridge"
    first_daily = data["menu_forecasts"][0]["daily_predictions"]
    assert len(first_daily) == 14
    assert first_daily[0]["date"] == (today_wib + timedelta(days=1)).isoformat()
    assert first_daily[0]["is_live_music"] is None

    # 4. File .joblib tidak ditemukan di actual_db -> wajib gagal 503
    monkeypatch.setenv("AE_MODEL_PATH", "models/tidak_ada.joblib")
    r_missing = client.get("/ai/forecast?horizon_days=7", headers={"x-service-key": "secret-ae-key"})
    assert r_missing.status_code == 503
