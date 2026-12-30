import fitz
from google.genai import types

MIN_TEXT_CHARS = 50  # below this a page is treated as scanned and sent as an image
DPI = 150


def to_parts(data: bytes, kind: str) -> list:
    """Build Gemini content parts: text for digital PDF pages, images for scanned pages/images."""
    if kind != "pdf":
        return [types.Part.from_bytes(data=data, mime_type=f"image/{kind}")]
    parts = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for i, page in enumerate(doc, 1):
            text = page.get_text().strip()
            if len("".join(text.split())) >= MIN_TEXT_CHARS:
                parts.append(types.Part.from_text(text=f"--- Page {i} ---\n{text}"))
            else:
                png = page.get_pixmap(dpi=DPI).tobytes("png")
                parts += [types.Part.from_text(text=f"--- Page {i} (image) ---"), types.Part.from_bytes(data=png, mime_type="image/png")]
    return parts
