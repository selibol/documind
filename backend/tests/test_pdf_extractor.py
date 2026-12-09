from inspect import signature
from typing import get_type_hints

import pymupdf
import pytest

from backend.app.schemas.common_document import CommonDocument, DocumentMetadata, ElementType
from backend.app.schemas.document import DocumentExtractionResponse
from backend.app.services.extractors.pdf import (
    EncryptedPDFError,
    InvalidPDFError,
    PDFExtractor,
)
from backend.app.services.extractors.protocol import DocumentExtractor
from backend.app.services.pdf_text_extractor import extract_pdf_text


def make_pdf(page_texts: list[str], title: str | None = None) -> bytes:
    document = pymupdf.open()
    for text in page_texts:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    if title:
        document.set_metadata({"title": title})
    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def make_metadata(filename: str = "example.pdf", **overrides) -> DocumentMetadata:
    values = {
        "filename": filename,
        "format": "pdf",
        "media_type": "application/pdf",
    }
    values.update(overrides)
    return DocumentMetadata(**values)


def test_pdf_extractor_implements_common_extractor_contract():
    extractor: DocumentExtractor = PDFExtractor()
    result = extractor.extract(make_pdf(["First page"]), make_metadata())

    assert isinstance(result, CommonDocument)
    assert extractor.format_name == "pdf"


def test_pdf_extractor_preserves_page_order_and_sequential_element_indexes():
    result = PDFExtractor().extract(
        make_pdf(["First page", "Second page", "Third page"]),
        make_metadata(),
    )

    assert [element.element_index for element in result.elements] == [0, 1, 2]
    assert [element.source.page_number for element in result.elements] == [1, 2, 3]
    assert [element.content.strip() for element in result.elements] == [
        "First page",
        "Second page",
        "Third page",
    ]
    assert all(element.element_type is ElementType.UNKNOWN for element in result.elements)


def test_blank_pdf_pages_keep_their_page_number_and_legacy_response_shape():
    pdf_bytes = make_pdf(["", "Visible text", ""])

    common_document = PDFExtractor().extract(pdf_bytes, make_metadata())
    legacy_result = extract_pdf_text(pdf_bytes, "example.pdf")

    assert common_document.metadata.properties["page_count"] == 3
    assert [element.source.page_number for element in common_document.elements] == [1, 2, 3]
    assert [element.content for element in common_document.elements] == ["", "Visible text\n", ""]
    assert legacy_result.model_dump() == {
        "filename": "example.pdf",
        "page_count": 3,
        "pages": [
            {"page_number": 1, "text": ""},
            {"page_number": 2, "text": "Visible text\n"},
            {"page_number": 3, "text": ""},
        ],
    }


def test_pdf_metadata_and_input_metadata_are_kept():
    pdf_bytes = make_pdf(["Metadata test"], title="PDF title")
    result = PDFExtractor().extract(
        pdf_bytes,
        make_metadata(
            filename="renamed.pdf",
            size_bytes=456,
            properties={"source": "upload"},
        ),
    )

    assert result.metadata.filename == "renamed.pdf"
    assert result.metadata.format == "pdf"
    assert result.metadata.media_type == "application/pdf"
    assert result.metadata.size_bytes == 456
    assert result.metadata.title == "PDF title"
    assert result.metadata.properties["source"] == "upload"
    assert result.metadata.properties["pdf_metadata"]["format"].startswith("PDF")


def test_pdf_extractor_preserves_turkish_text(monkeypatch: pytest.MonkeyPatch):
    expected_text = "İstanbul, Iğdır, Şanlıurfa, Çorum, Ödemiş, Üsküdar.\n"

    class FakePage:
        def get_text(self) -> str:
            return expected_text

    class FakePDF:
        needs_pass = False
        page_count = 1
        metadata = {}

        def load_page(self, index: int) -> FakePage:
            assert index == 0
            return FakePage()

        def close(self) -> None:
            pass

    monkeypatch.setattr(pymupdf, "open", lambda **_: FakePDF())

    result = PDFExtractor().extract(b"pdf bytes", make_metadata())

    assert result.elements[0].content == expected_text


@pytest.mark.parametrize("content", [b"", b"not a PDF"])
def test_pdf_extractor_rejects_empty_or_corrupted_content(content: bytes):
    with pytest.raises(InvalidPDFError):
        PDFExtractor().extract(content, make_metadata())


def test_pdf_extractor_rejects_encrypted_pdf():
    document = pymupdf.open()
    document.new_page()
    encrypted_pdf = document.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret",
        owner_pw="owner",
    )
    document.close()

    with pytest.raises(EncryptedPDFError):
        PDFExtractor().extract(encrypted_pdf, make_metadata())


def test_legacy_extraction_function_signature_and_return_type_are_preserved():
    assert list(signature(extract_pdf_text).parameters) == ["pdf_bytes", "filename"]
    assert get_type_hints(extract_pdf_text)["return"] is DocumentExtractionResponse

    result = extract_pdf_text(make_pdf(["Compatible output"]), "legacy.pdf")

    assert isinstance(result, DocumentExtractionResponse)
    assert result.model_dump() == {
        "filename": "legacy.pdf",
        "page_count": 1,
        "pages": [{"page_number": 1, "text": "Compatible output\n"}],
    }
