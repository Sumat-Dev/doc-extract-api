import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .api.routes import router
from .core.errors import ApiError

log = logging.getLogger("extract")
app = FastAPI(title="Doc Extract API")
app.include_router(router)


def _err(request: Request, status: int, code: str, msg: str, headers=None):
    rid = getattr(request.state, "request_id", "")
    return JSONResponse({"request_id": rid, "error": {"code": code, "message": msg}}, status, {**(headers or {}), "X-Request-ID": rid})


@app.middleware("http")
async def request_id(request: Request, call_next):
    request.state.request_id = rid = uuid.uuid4().hex
    try:
        resp = await call_next(request)
    except Exception:
        log.exception("unhandled request_id=%s", rid)  # traceback only, no document content
        return _err(request, 500, "internal_error", "Internal error")
    resp.headers["X-Request-ID"] = rid
    return resp


@app.exception_handler(ApiError)
async def _api_error(request, e: ApiError):
    return _err(request, e.status, e.code, e.message, e.headers)


@app.exception_handler(RequestValidationError)
async def _bad_request(request, e):
    return _err(request, 422, "invalid_request", "Missing file or invalid schema_type (receipt|contract|resume)")
