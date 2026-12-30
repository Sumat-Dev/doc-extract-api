# doc-extract-api

`POST /extract` turns a receipt, contract or resume (PDF/PNG/JPEG) into JSON validated against a Pydantic schema, using Gemini structured (JSON-schema) outputs. Stateless: nothing is written to disk.

## Run

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # put your GEMINI_API_KEY in .env (git-ignored)
.venv/bin/uvicorn app.main:app --env-file .env
```

Or with Docker:

```bash
docker build -t doc-extract .
docker run -p 8000:8000 --env-file .env doc-extract
```

The app doesn't read `.env` itself: pass it with `--env-file` as above.

## Use

| Endpoint | |
|---|---|
| `POST /extract` | multipart form: `file` (PDF/PNG/JPEG), `schema_type` (`receipt` \| `contract` \| `resume`) |
| `GET /healthz` | liveness |
| `GET /docs` | interactive Swagger UI (also a quick way to try uploads) |

```bash
curl -F file=@receipt.pdf -F schema_type=receipt localhost:8000/extract
```

```json
{
  "request_id": "…", "schema_type": "receipt", "schema_version": "v1",
  "sha256": "…", "cached": false,
  "data": { "merchant_name": "…", "total": 3.5, "…": "…" }
}
```

**Postman:** POST `http://localhost:8000/extract`, Body → form-data, add `file` (change the key's type to File) and `schema_type` (Text). Don't set Content-Type yourself.

Errors return `{"request_id": "…", "error": {"code": "…", "message": "…"}}`. Every response has an `X-Request-ID` header.

| Status | Cause |
|---|---|
| 400 | empty, corrupt or password-protected PDF; too many pages |
| 413 | file too large |
| 415 | not a PDF, PNG or JPEG (checked by content, not the declared type) |
| 422 | missing file or unknown `schema_type`; no schema-valid output after retries |
| 429 | Gemini rate limit |
| 502 / 504 | Gemini request failed (including a bad API key or model name) / timed out |
| 500 | `GEMINI_API_KEY` not set |

## How it works

Request flow, one layer per package under `app/`:

```
api/routes.py           Router     HTTP only: parse form, cap upload size, call service
services/extraction.py  Service    guard → cache lookup → preprocess → extract
extractors/             Extractor  preprocess.py: digital PDF pages as text, scanned pages/images as images
                                   llm.py: Gemini call, Pydantic validation, retry with error feedback
schemas.py              Schema     Receipt / Contract / Resume + versions
core/                   Guardrails guardrails.py (size, magic bytes, page count), errors.py (ApiError)
main.py                 App wiring: request-id middleware, error handlers
```

- Invalid or truncated model output is retried up to 2 times with the validation error fed back, then returns 422.
- Results are cached by `sha256(file) + schema_type + schema_version`. Change a schema → bump its version in `schemas.py` to invalidate cached results.
- Logs hold request id, hash, schema, status and latency, never document content.

## Config

| Env var | Default | |
|---|---|---|
| `GEMINI_API_KEY` | — | required |
| `MODEL` | `gemini-3.5-flash` | any Gemini model that supports JSON-schema output and image input |
| `MAX_FILE_MB` | `20` | |
| `MAX_PAGES` | `20` | PDF page limit |
| `CACHE_SIZE` | `256` | in-memory entries; `0` disables |
| `LLM_TIMEOUT_S` | `60` | |

## Limits

- The cache is per-process memory: lost on restart, not shared between replicas, and it holds extracted data (possibly PII). Set `CACHE_SIZE=0` to turn it off.
- No auth or rate limiting of its own: put it behind a gateway.
- The whole file is buffered in memory (fine at the 20 MB cap); requests are synchronous, with no job queue.

## Test

```bash
.venv/bin/pytest
```

Tests stub the Gemini client, so they need no API key.
