import pytest
from fastapi.testclient import TestClient

from app import main
from app.core import guardrails
from app.extractors import llm
from app.services import extraction
from app.core.errors import ApiError

c = TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def stub(monkeypatch):
    extraction._cache.clear()
    calls = []

    async def fake(blocks, model_cls):
        calls.append(model_cls.__name__)
        if fake.err:
            raise fake.err
        return {"ok": True}

    fake.err = None
    monkeypatch.setattr(llm, "extract", fake)
    fake.calls = calls
    return fake


def post(data, schema="receipt", name="a.pdf"):
    return c.post("/extract", data={"schema_type": schema}, files={"file": (name, data)})


def test_happy_and_cache(text_pdf, stub):
    r = post(text_pdf)
    assert r.status_code == 200 and r.json()["cached"] is False and r.headers["X-Request-ID"]
    r2 = post(text_pdf)
    assert r2.json()["cached"] is True and r2.json()["data"] == {"ok": True} and len(stub.calls) == 1
    post(text_pdf, "resume")  # different schema -> different cache key
    assert len(stub.calls) == 2


def test_errors(text_pdf, stub, monkeypatch):
    assert post(b"hello").status_code == 415
    assert post(b"%PDF-1.4 x").status_code == 400
    assert post(text_pdf, "bogus").status_code == 422
    assert c.post("/extract", data={"schema_type": "receipt"}).status_code == 422
    with monkeypatch.context() as m:
        m.setattr(guardrails, "MAX_BYTES", 10)
        assert post(text_pdf).status_code == 413
    stub.err = ApiError(429, "rate_limited", "x", {"Retry-After": "3"})
    r = post(text_pdf)
    assert r.status_code == 429 and r.headers["Retry-After"] == "3" and r.json()["error"]["code"] == "rate_limited"
    stub.err = RuntimeError("boom")
    r = post(text_pdf)
    assert r.status_code == 500 and r.json()["request_id"]
