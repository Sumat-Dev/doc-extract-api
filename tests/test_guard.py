import fitz
import pytest

from app.core import guardrails as guard
from app.core.errors import ApiError


def code(data):
    with pytest.raises(ApiError) as e:
        guard.check(data)
    return e.value.status, e.value.code


def test_ok(text_pdf):
    assert guard.check(text_pdf) == "pdf"
    assert guard.check(b"\x89PNG\r\n\x1a\nxx") == "png"
    assert guard.check(b"\xff\xd8\xffxx") == "jpeg"


def test_rejects():
    assert code(b"") == (400, "empty_file")
    assert code(b"hello") == (415, "unsupported_type")
    assert code(b"%PDF-1.4 garbage") == (400, "corrupt_pdf")


def test_encrypted():
    doc = fitz.open()
    doc.new_page()
    data = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    assert code(data) == (400, "encrypted_pdf")


def test_too_many_pages(monkeypatch):
    monkeypatch.setattr(guard, "MAX_PAGES", 1)
    doc = fitz.open()
    doc.new_page(), doc.new_page()
    assert code(doc.tobytes()) == (400, "too_many_pages")
