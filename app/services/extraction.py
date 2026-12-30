import asyncio
import hashlib
import os
from collections import OrderedDict

from ..core import guardrails
from ..extractors import llm, preprocess
from ..schemas import SCHEMAS

# shortcut: per-process LRU holding extracted PII in RAM; move to Redis/DB for multi-replica, CACHE_SIZE=0 disables.
CACHE_SIZE = int(os.getenv("CACHE_SIZE", "256"))
_cache: "OrderedDict[str, dict]" = OrderedDict()


async def extract_document(data: bytes, schema_type: str) -> dict:
    """Guard -> cache lookup -> preprocess -> LLM extract. Raises ApiError."""
    kind = await asyncio.to_thread(guardrails.check, data)
    model_cls, version = SCHEMAS[schema_type]
    sha = hashlib.sha256(data).hexdigest()
    key = f"{sha}:{schema_type}:{version}"
    cached = key in _cache
    if cached:
        _cache.move_to_end(key)
        result = _cache[key]
    else:
        parts = await asyncio.to_thread(preprocess.to_parts, data, kind)
        result = await llm.extract(parts, model_cls)
        if CACHE_SIZE > 0:
            _cache[key] = result
            while len(_cache) > CACHE_SIZE:
                _cache.popitem(last=False)
    return {"schema_type": schema_type, "schema_version": version, "sha256": sha, "cached": cached, "data": result}
