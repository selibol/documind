from backend.app.schemas.common_document import DocumentMetadata
from backend.app.schemas.document import DocumentExtractionResponse, ExtractedPage
from backend.app.services.extractors.pdf import (
    EncryptedPDFError,
    InvalidPDFError,
    MAX_PDF_PAGES,
    PDFPageLimitError,
    PDFExtractor,
)


def extract_pdf_text(pdf_bytes: bytes, filename: str) -> DocumentExtractionResponse:
    """Backward-compatible adapter returning the existing page-based response."""
    metadata = DocumentMetadata(
        filename=filename,
        format="pdf",
        media_type="application/pdf",
        size_bytes=len(pdf_bytes),
    )
    document = PDFExtractor().extract(pdf_bytes, metadata)
    page_count = document.metadata.properties["page_count"]
    text_by_page = {
        element.source.page_number: element.content
        for element in document.elements
        if element.source.page_number is not None and isinstance(element.content, str)
    }

    return DocumentExtractionResponse(
        filename=document.metadata.filename,
        page_count=page_count,
        pages=[
            ExtractedPage(page_number=page_number, text=text_by_page.get(page_number, ""))
            for page_number in range(1, page_count + 1)
        ],
    )
