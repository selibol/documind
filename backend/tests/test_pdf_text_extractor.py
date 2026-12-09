import pymupdf
import pytest

from backend.app.services.pdf_text_extractor import (
    EncryptedPDFError,
    InvalidPDFError,
    MAX_PDF_PAGES,
    PDFPageLimitError,
    extract_pdf_text,
)


def make_pdf(page_texts: list[str]) -> bytes:
    document = pymupdf.open()
    for text in page_texts:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def test_extracts_text_from_a_valid_pdf_page():
    result = extract_pdf_text(make_pdf(["Extracted text"]), "example.pdf")

    assert result.model_dump() == {
        "filename": "example.pdf",
        "page_count": 1,
        "pages": [{"page_number": 1, "text": "Extracted text\n"}],
    }


def test_extracts_text_from_multiple_pages_in_order():
    result = extract_pdf_text(make_pdf(["First page", "Second page"]), "multi.pdf")

    assert result.page_count == 2
    assert [page.page_number for page in result.pages] == [1, 2]
    assert [page.text.strip() for page in result.pages] == ["First page", "Second page"]


def test_textless_page_returns_empty_text():
    result = extract_pdf_text(make_pdf([""]), "blank.pdf")

    assert result.page_count == 1
    assert result.pages[0].text == ""


@pytest.mark.parametrize("pdf_bytes", [b"", b"not a pdf"])
def test_rejects_empty_or_invalid_pdf_bytes(pdf_bytes: bytes):
    with pytest.raises(InvalidPDFError):
        extract_pdf_text(pdf_bytes, "invalid.pdf")


def test_rejects_password_protected_pdf():
    document = pymupdf.open()
    document.new_page()
    encrypted_pdf = document.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret",
        owner_pw="owner",
    )
    document.close()

    with pytest.raises(EncryptedPDFError):
        extract_pdf_text(encrypted_pdf, "encrypted.pdf")


def test_rejects_pdf_over_page_limit():
    pdf_bytes = make_pdf([""] * (MAX_PDF_PAGES + 1))

    with pytest.raises(PDFPageLimitError):
        extract_pdf_text(pdf_bytes, "too-many-pages.pdf")
