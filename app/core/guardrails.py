import os

import fitz

from .errors import ApiError

MAX_BYTES = int(os.getenv("MAX_FILE_MB", "20")) * 1024 * 1024
MAX_PAGES = int(os.getenv("MAX_PAGES", "20"))
MAGIC = {b"%PDF-": "pdf", b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpeg"}


async def read_capped(upload) -> bytes:
    data = await upload.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ApiError(413, "file_too_large", f"File exceeds {MAX_BYTES // 1024 // 1024} MB")
    return data


def check(data: bytes) -> str:
    """Return 'pdf' | 'png' | 'jpeg' or raise ApiError. Ignores client-declared MIME type."""
    if not data:
        raise ApiError(400, "empty_file", "File is empty")
    kind = next((k for m, k in MAGIC.items() if data.startswith(m)), None)
    if kind is None:
        raise ApiError(415, "unsupported_type", "Only PDF, PNG and JPEG are supported")
    if kind == "pdf":
        try:
            with fitz.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise ApiError(400, "encrypted_pdf", "Password-protected PDFs are not supported")
                if doc.page_count == 0:
                    raise ApiError(400, "empty_pdf", "PDF has no pages")
                if doc.page_count > MAX_PAGES:
                    raise ApiError(400, "too_many_pages", f"PDF has {doc.page_count} pages; max is {MAX_PAGES}")
        except ApiError:
            raise
        except Exception:
            raise ApiError(400, "corrupt_pdf", "PDF could not be opened")
    return kind
