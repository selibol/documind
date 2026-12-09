from collections.abc import Callable

from backend.app.schemas.common_document import CommonDocument, DocumentMetadata
from backend.app.services.extractors.pdf import PDFExtractor
from backend.app.services.extractors.protocol import DocumentExtractor

MAX_DOCUMENT_SIZE_BYTES = 10 * 1024 * 1024
_PDF_HEADER = b"%PDF-"
_PDF_HEADER_SEARCH_BYTES = 1024

ContentMatcher = Callable[[bytes], bool]


class DocumentIngestionError(Exception):
    """Base class for framework-independent ingestion errors."""


class EmptyDocumentError(DocumentIngestionError):
    """Raised when no file content was supplied."""


class DocumentTooLargeError(DocumentIngestionError):
    """Raised when the supplied content is larger than the configured limit."""


class UnsupportedDocumentFormatError(DocumentIngestionError):
    """Raised when no registered extractor matches the file content."""


class ExtractorRegistry:
    """Small ordered registry mapping content matchers to extractors."""

    def __init__(self) -> None:
        self._entries: list[tuple[DocumentExtractor, ContentMatcher]] = []

    def register(self, extractor: DocumentExtractor, matcher: ContentMatcher) -> None:
        if any(existing.format_name == extractor.format_name for existing, _ in self._entries):
            raise ValueError(f"An extractor for format '{extractor.format_name}' is already registered")
        self._entries.append((extractor, matcher))

    def select(self, content: bytes) -> DocumentExtractor:
        for extractor, matcher in self._entries:
            if matcher(content):
                return extractor
        raise UnsupportedDocumentFormatError("Unsupported or unrecognized document format.")


def _has_pdf_signature(content: bytes) -> bool:
    # PDF readers accept the header near the start of a file, not only at byte 0.
    return _PDF_HEADER in content[:_PDF_HEADER_SEARCH_BYTES]


def create_default_registry() -> ExtractorRegistry:
    registry = ExtractorRegistry()
    registry.register(PDFExtractor(), _has_pdf_signature)
    return registry


class DocumentIngestionService:
    def __init__(
        self,
        registry: ExtractorRegistry | None = None,
        max_file_size_bytes: int = MAX_DOCUMENT_SIZE_BYTES,
    ) -> None:
        if max_file_size_bytes <= 0:
            raise ValueError("max_file_size_bytes must be greater than zero")

        self.registry = registry if registry is not None else create_default_registry()
        self.max_file_size_bytes = max_file_size_bytes

    def ingest(
        self,
        content: bytes,
        filename: str,
        media_type: str | None = None,
    ) -> CommonDocument:
        """Validate already-read bytes, select an extractor, and return a document.

        The size check is defense in depth: callers handling HTTP uploads must
        enforce the same limit while streaming the request, before building bytes.
        """
        if not content:
            raise EmptyDocumentError("The uploaded file is empty.")
        if len(content) > self.max_file_size_bytes:
            raise DocumentTooLargeError(
                f"The uploaded file exceeds the configured size limit of {self.max_file_size_bytes} bytes."
            )

        extractor = self.registry.select(content)
        metadata = DocumentMetadata(
            filename=filename,
            format=extractor.format_name,
            media_type=media_type,
            size_bytes=len(content),
        )
        return extractor.extract(content, metadata)
