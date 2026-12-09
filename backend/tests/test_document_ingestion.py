import pymupdf
import pytest

from backend.app.schemas.common_document import (
    CommonDocument,
    DocumentElement,
    DocumentMetadata,
    ElementType,
)
from backend.app.services.document_ingestion import (
    DocumentIngestionService,
    DocumentTooLargeError,
    EmptyDocumentError,
    ExtractorRegistry,
    UnsupportedDocumentFormatError,
)
from backend.app.services.extractors.pdf import InvalidPDFError


def make_pdf(text: str = "Ingestion test") -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    if text:
        page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


class MarkerExtractor:
    format_name = "marker"

    def __init__(self) -> None:
        self.received_content: bytes | None = None
        self.received_metadata: DocumentMetadata | None = None

    def extract(self, content: bytes, metadata: DocumentMetadata) -> CommonDocument:
        self.received_content = content
        self.received_metadata = metadata
        return CommonDocument(
            metadata=metadata,
            elements=[
                DocumentElement(
                    element_index=0,
                    element_type=ElementType.UNKNOWN,
                    content="marker content",
                )
            ],
        )


def test_default_registry_selects_pdf_extractor_from_content_signature():
    content = make_pdf()

    result = DocumentIngestionService().ingest(
        content,
        filename="renamed.txt",
        media_type="text/plain",
    )

    assert result.metadata.format == "pdf"
    assert result.metadata.filename == "renamed.txt"
    assert result.metadata.media_type == "text/plain"
    assert result.metadata.size_bytes == len(content)
    assert isinstance(result.elements[0].source.page_number, int)


def test_metadata_is_passed_to_the_selected_extractor():
    extractor = MarkerExtractor()
    registry = ExtractorRegistry()
    registry.register(extractor, lambda content: content.startswith(b"MARKER:"))
    service = DocumentIngestionService(registry=registry)
    content = b"MARKER:payload"

    result = service.ingest(content, filename="notes.mock", media_type="application/x-marker")

    assert result.metadata is extractor.received_metadata
    assert extractor.received_content == content
    assert extractor.received_metadata is not None
    assert extractor.received_metadata.filename == "notes.mock"
    assert extractor.received_metadata.format == "marker"
    assert extractor.received_metadata.media_type == "application/x-marker"
    assert extractor.received_metadata.size_bytes == len(content)


def test_empty_content_is_rejected_before_format_detection():
    with pytest.raises(EmptyDocumentError, match="empty"):
        DocumentIngestionService().ingest(b"", filename="empty.pdf")


def test_corrupted_pdf_signature_reaches_pdf_extractor_and_keeps_its_error():
    with pytest.raises(InvalidPDFError):
        DocumentIngestionService().ingest(b"%PDF-1.7\ncorrupted", filename="broken.pdf")


def test_pdf_extension_does_not_make_non_pdf_content_a_pdf():
    with pytest.raises(UnsupportedDocumentFormatError):
        DocumentIngestionService().ingest(b"plain text, not a PDF", filename="fake.pdf")


def test_pdf_content_is_accepted_even_when_extension_and_mime_disagree():
    content = make_pdf("Still a PDF")

    result = DocumentIngestionService().ingest(
        content,
        filename="document.txt",
        media_type="text/plain",
    )

    assert result.metadata.format == "pdf"
    assert result.metadata.filename == "document.txt"
    assert result.metadata.media_type == "text/plain"


def test_unrecognized_content_is_reported_as_unsupported():
    with pytest.raises(UnsupportedDocumentFormatError, match="Unsupported"):
        DocumentIngestionService().ingest(b"unknown binary data", filename="file.bin")


def test_byte_limit_is_enforced_by_ingestion_service():
    registry = ExtractorRegistry()
    extractor = MarkerExtractor()
    registry.register(extractor, lambda content: True)
    service = DocumentIngestionService(registry=registry, max_file_size_bytes=8)

    with pytest.raises(DocumentTooLargeError, match="size limit"):
        service.ingest(b"123456789", filename="large.mock")


def test_new_extractor_can_be_registered_and_selected_by_its_matcher():
    extractor = MarkerExtractor()
    registry = ExtractorRegistry()
    registry.register(extractor, lambda content: content.startswith(b"MARKER:"))

    assert registry.select(b"MARKER:data") is extractor

    result = DocumentIngestionService(registry=registry).ingest(
        b"MARKER:data",
        filename="custom.mock",
    )
    assert result.elements[0].content == "marker content"


def test_duplicate_format_registration_is_rejected():
    registry = ExtractorRegistry()
    registry.register(MarkerExtractor(), lambda content: content.startswith(b"A"))

    with pytest.raises(ValueError, match="already registered"):
        registry.register(MarkerExtractor(), lambda content: content.startswith(b"B"))
