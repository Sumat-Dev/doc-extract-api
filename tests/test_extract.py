import asyncio
import json
from types import SimpleNamespace as NS

import httpx
import pytest
from google.genai import errors, types

from app.extractors import llm as ex
from app.core.errors import ApiError
from app.schemas import Receipt

GOOD = json.dumps({"merchant_name": "ACME", "date": None, "currency": "USD", "line_items": [], "subtotal": None, "tax": None, "total": 3.5})


def resp(text, stop=types.FinishReason.STOP):
    return NS(text=text, candidates=[NS(finish_reason=stop)])


async def _nosleep(_):
    pass


class Stub:
    def __init__(self, *outs):
        self.outs, self.calls = list(outs), []
        self.aio = NS(models=NS(generate_content=self.create))

    async def create(self, **kw):
        self.calls.append([p.text for c in kw["contents"] for p in c.parts])
        o = self.outs.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def use(monkeypatch, stub):
    monkeypatch.setattr(ex, "client", lambda: stub)
    return stub


async def run():
    return await ex.extract([types.Part.from_text(text="doc")], Receipt)


async def test_valid_first_try(monkeypatch):
    s = use(monkeypatch, Stub(resp(GOOD)))
    assert (await run())["total"] == 3.5 and len(s.calls) == 1


async def test_retry_with_error_feedback(monkeypatch):
    s = use(monkeypatch, Stub(resp('{"merchant_name": 1}'), resp(GOOD)))
    assert (await run())["merchant_name"] == "ACME"
    assert "invalid" in s.calls[1][-1] and "merchant_name" in s.calls[1][-1]


async def test_exhausted_and_truncated(monkeypatch):
    use(monkeypatch, Stub(resp("{}"), resp(GOOD, types.FinishReason.MAX_TOKENS), resp("nope")))
    with pytest.raises(ApiError) as e:
        await run()
    assert e.value.status == 422


@pytest.mark.parametrize("exc,status", [
    (errors.ClientError(429, {"error": {"message": "quota"}}), 429),
    (errors.ClientError(400, {"error": {"message": "bad"}}), 502),
    (errors.ServerError(503, {"error": {"message": "down"}}), 502),
    (errors.ServerError(504, {"error": {"message": "deadline"}}), 504),
    (httpx.ReadTimeout("t"), 504),
    (httpx.ConnectError("c"), 502),
])
async def test_error_mapping(monkeypatch, exc, status):
    monkeypatch.setattr(ex.asyncio, "sleep", _nosleep)
    use(monkeypatch, Stub(exc, exc, exc))
    with pytest.raises(ApiError) as e:
        await run()
    assert e.value.status == status
    assert status == 504 and "timed out" in e.value.message or "Gemini" in e.value.message


def test_missing_key(monkeypatch):
    monkeypatch.setattr(ex, "_client", None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ApiError) as e:
        ex.client()
    assert e.value.status == 500


async def test_503_is_retried(monkeypatch):
    monkeypatch.setattr(ex.asyncio, "sleep", _nosleep)
    s = use(monkeypatch, Stub(errors.ServerError(503, {"error": {"message": "busy"}}), resp(GOOD)))
    assert (await run())["total"] == 3.5 and len(s.calls) == 2
