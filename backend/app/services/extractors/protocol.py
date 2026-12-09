from typing import Protocol

from backend.app.schemas.common_document import CommonDocument, DocumentMetadata


class DocumentExtractor(Protocol):
    """Contract implemented by extractors for supported document formats."""

    format_name: str

    def extract(self, content: bytes, metadata: DocumentMetadata) -> CommonDocument:
        """Extract a format-independent document from file bytes."""
        ...
