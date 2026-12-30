from app.extractors.preprocess import to_parts


def test_text_pdf_uses_text(text_pdf):
    parts = to_parts(text_pdf, "pdf")
    assert len(parts) == 1 and "ACME" in parts[0].text


def test_scanned_pdf_uses_image(scanned_pdf):
    assert any(p.inline_data for p in to_parts(scanned_pdf, "pdf"))


def test_image_passthrough():
    p = to_parts(b"\x89PNG\r\n\x1a\nxx", "png")[0]
    assert p.inline_data.mime_type == "image/png"
