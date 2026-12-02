"""Pengujian endpoint /health, autentikasi, kontrak JSON, dan /ai/forecast."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from ae_api.main import app
from ae_api.services import ml_service
from contracts.validate_forecast_contract import validate_forecast_payload

client = TestClient(app)


def test_health_public():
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
    resp = client.get("/ai/forecast?horizon_days=7", headers={"x-service-key": "secret-ae-key"})
    assert resp.status_code == 200
    data = resp.json()
    assert validate_forecast_payload(data) == []
    assert data["model_meta"]["model_version"] == "v1.0-rf"
    assert data["model_meta"]["model_name"] == "Random Forest (n=200, depth=4)"
    assert len(data["menu_forecasts"]) == 13


def test_forecast_filter_menu_and_horizon_14(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "secret-ae-key")
    resp = client.get("/ai/forecast?horizon_days=14&menu_id=1", headers={"x-service-key": "secret-ae-key"})
    assert resp.status_code == 200
    data = resp.json()
    assert validate_forecast_payload(data) == []
    assert len(data["menu_forecasts"]) == 1
    assert data["menu_forecasts"][0]["menu_id"] == 1
    assert len(data["menu_forecasts"][0]["daily_predictions"]) == 14


def test_forecast_rejects_bool_and_invalid_params(monkeypatch):
    monkeypatch.setenv("AE_API_KEY", "secret-ae-key")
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
