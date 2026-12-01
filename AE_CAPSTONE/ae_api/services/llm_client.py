"""Wrapper Google Gemini API dengan client reuse, thinking_config adaptif, dan timeout ketat."""
import concurrent.futures
import json
import threading
from typing import Any, Optional

from ae_api.core.config import get_settings

_CLIENT_LOCK = threading.Lock()
_CLIENT_CACHE: dict[str, Any] = {}


def _get_client(api_key: str) -> Any:
    """Menggunakan ulang instance genai.Client per api_key untuk mengurangi overhead koneksi."""
    from google import genai

    with _CLIENT_LOCK:
        client = _CLIENT_CACHE.get(api_key)
        if client is None:
            client = genai.Client(api_key=api_key)
            _CLIENT_CACHE[api_key] = client
        return client


def _build_thinking_config(model_name: str, types_mod: Any) -> Optional[Any]:
    """Menyesuaikan thinking_config berdasarkan seri model Gemini agar latensi tetap rendah."""
    lower = model_name.lower()
    if "gemini-3.8" in lower:
        return types_mod.ThinkingConfig(thinking_level=types_mod.ThinkingLevel.LOW)
    if "gemini-3" in lower:
        return types_mod.ThinkingConfig(thinking_level=types_mod.ThinkingLevel.MINIMAL)
    if "gemini-2.5" in lower:
        return types_mod.ThinkingConfig(thinking_budget=0)
    return None


def _call_gemini_sync(
    client: Any,
    types_mod: Any,
    model_name: str,
    system_instruction: str,
    user_prompt: str,
) -> str:
    thinking_cfg = _build_thinking_config(model_name, types_mod)
    cfg_kwargs: dict[str, Any] = {
        "system_instruction": system_instruction,
        "response_mime_type": "application/json",
        "temperature": 0.3,
        "max_output_tokens": 1024,
    }
    if thinking_cfg is not None:
        cfg_kwargs["thinking_config"] = thinking_cfg

    response = client.models.generate_content(
        model=model_name,
        contents=user_prompt,
        config=types_mod.GenerateContentConfig(**cfg_kwargs),
    )
    return response.text or ""


def generate_structured_json(
    system_instruction: str,
    user_prompt: str,
    timeout_sec: Optional[float] = None,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Memanggil Gemini API dalam timeout ketat; mengembalikan (dict, None) atau (None, reason)."""
    settings = get_settings()
    if not settings.gemini_api_key:
        return None, "GEMINI_API_KEY belum dikonfigurasi."

    # Muat SDK dan client sebelum countdown timeout agar impor modul tidak memotong jatah 6 detik
    try:
        from google.genai import types

        client = _get_client(settings.gemini_api_key)
    except Exception as exc:
        return None, f"Inisialisasi klien Gemini gagal: {type(exc).__name__}"

    effective_timeout = timeout_sec if timeout_sec is not None else settings.gemini_timeout_sec
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = executor.submit(
        _call_gemini_sync,
        client,
        types,
        settings.gemini_model,
        system_instruction,
        user_prompt,
    )
    try:
        raw_text = future.result(timeout=effective_timeout)
    except concurrent.futures.TimeoutError:
        future.cancel()
        executor.shutdown(wait=False, cancel_futures=True)
        return None, f"Permintaan Gemini melewati batas timeout {effective_timeout:.1f} detik."
    except Exception as exc:
        executor.shutdown(wait=False, cancel_futures=True)
        return None, f"Layanan Gemini gagal diakses: {type(exc).__name__}"
    else:
        executor.shutdown(wait=False)

    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return None, "Respons Gemini bukan JSON terstruktur yang valid."

    if not isinstance(parsed, dict):
        return None, "Respons JSON Gemini harus berupa objek."
    return parsed, None
