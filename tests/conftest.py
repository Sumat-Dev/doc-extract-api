import fitz
import pytest


@pytest.fixture
def text_pdf():
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "ACME Store receipt 2024-01-02 Coffee 3.50 Total 3.50 USD thank you")
    return doc.tobytes()


@pytest.fixture
def scanned_pdf():
    src = fitz.open()
    p = src.new_page()
    p.draw_rect(fitz.Rect(50, 50, 200, 200), fill=(0, 0, 0))
    png = p.get_pixmap(dpi=50).tobytes("png")
    doc = fitz.open()
    doc.new_page().insert_image(fitz.Rect(0, 0, 200, 200), stream=png)  # image only, no text layer
    return doc.tobytes()
