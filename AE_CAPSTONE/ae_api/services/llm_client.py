"""Wrapper Google Gemini API dengan batas timeout ketat 6 detik untuk Vercel."""
import concurrent.futures
import json
from typing import Any, Optional

from ae_api.core.config import get_settings


def _call_gemini_sync(api_key: str, model_name: str, system_instruction: str, user_prompt: str) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            temperature=0.3,
            max_output_tokens=700,
        ),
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

    effective_timeout = timeout_sec if timeout_sec is not None else settings.gemini_timeout_sec
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = executor.submit(
        _call_gemini_sync,
        settings.gemini_api_key,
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
