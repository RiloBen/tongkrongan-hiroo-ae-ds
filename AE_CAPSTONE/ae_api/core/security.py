"""Autentikasi header x-service-key (konstan-time comparison)."""
import secrets
from fastapi import Header, HTTPException
from ae_api.core.config import get_settings


def authorize(x_service_key: str = Header(default="")) -> None:
    """Memvalidasi service key antar Backend Express dan ae_api."""
    expected = get_settings().ae_api_key
    if not expected:
        raise HTTPException(status_code=503, detail="AE_API_KEY is not configured")
    if not secrets.compare_digest(x_service_key, expected):
        raise HTTPException(status_code=401, detail="Invalid service key")
