import asyncio
import logging
import os

import httpx
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from ..core.errors import ApiError

MODEL = os.getenv("MODEL", "gemini-3.5-flash")
MAX_RETRIES = 2
log = logging.getLogger("extract")
SYSTEM = (
    "You extract structured data from business documents. Use only what the document states; "
    "use null when a value is absent; never invent values. Dates are ISO 8601."
)
_client = None


def client() -> genai.Client:
    global _client
    if _client is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise ApiError(500, "misconfigured", "GEMINI_API_KEY is not set")
        timeout_ms = int(float(os.getenv("LLM_TIMEOUT_S", "60")) * 1000)
        _client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=timeout_ms))
    return _client


def _user(*texts_or_parts) -> types.Content:
    return types.Content(role="user", parts=[p if isinstance(p, types.Part) else types.Part.from_text(text=p) for p in texts_or_parts])


async def _generate(contents, config):
    """One Gemini call; retries transient 503s, maps failures to ApiError (with Gemini's reason)."""
    for attempt in range(3):
        try:
            return await client().aio.models.generate_content(model=MODEL, contents=contents, config=config)
        except errors.APIError as e:
            if e.code == 503 and attempt < 2:
                await asyncio.sleep(1 + attempt)
                continue
            reason = f"Gemini {e.code} {e.status}: {str(e.message)[:300]}"
            log.warning("upstream error model=%s %s", MODEL, reason)  # no document content in these
            status = {429: 429, 504: 504}.get(e.code, 502)
            raise ApiError(status, {429: "rate_limited", 504: "upstream_timeout"}.get(e.code, "upstream_error"), reason)
        except httpx.TimeoutException:
            raise ApiError(504, "upstream_timeout", "Gemini request timed out")
        except httpx.HTTPError as e:
            raise ApiError(502, "upstream_error", f"Gemini request failed: {type(e).__name__}")


async def extract(parts: list, model_cls) -> dict:
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        response_mime_type="application/json",
        response_json_schema=model_cls.model_json_schema(),
        temperature=0,
        max_output_tokens=8192,
    )
    contents = [_user(*parts, f"Extract this document as a {model_cls.__name__}.")]
    err = "no attempt"
    for _ in range(MAX_RETRIES + 1):
        resp = await _generate(contents, config)
        text = resp.text or ""
        finish = resp.candidates[0].finish_reason if resp.candidates else None
        if finish != types.FinishReason.STOP:
            err = f"output ended with finish_reason={finish}; keep it shorter"
        else:
            try:
                return model_cls.model_validate_json(text).model_dump()
            except (ValidationError, ValueError) as e:
                err = str(e)
        contents += [
            types.Content(role="model", parts=[types.Part.from_text(text=text or "{}")]),
            _user(f"That output was invalid: {err}\nReturn corrected JSON."),
        ]
    raise ApiError(422, "extraction_failed", "Could not produce schema-valid output")
