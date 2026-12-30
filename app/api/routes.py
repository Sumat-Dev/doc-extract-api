import logging
import time
from enum import Enum

from fastapi import APIRouter, File, Form, Request, UploadFile

from ..core import guardrails
from ..schemas import SCHEMAS
from ..services import extraction

log = logging.getLogger("extract")
router = APIRouter()
SchemaType = Enum("SchemaType", {k: k for k in SCHEMAS}, type=str)


@router.get("/healthz")
async def healthz():
    return {"ok": True}


@router.post("/extract")
async def extract(request: Request, schema_type: SchemaType = Form(...), file: UploadFile = File(...)):
    t0 = time.monotonic()
    data = await guardrails.read_capped(file)
    out = await extraction.extract_document(data, schema_type.value)
    rid = request.state.request_id
    log.info("ok request_id=%s sha=%s schema=%s cached=%s ms=%d", rid, out["sha256"][:12], schema_type.value, out["cached"], (time.monotonic() - t0) * 1000)
    return {"request_id": rid, **out}
