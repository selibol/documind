import pymupdf

from backend.app.schemas.document import DocumentExtractionResponse, ExtractedPage

MAX_PDF_PAGES = 100


class InvalidPDFError(Exception):
    """Raised when the supplied bytes cannot be opened as a PDF."""


class EncryptedPDFError(Exception):
    """Raised when a PDF requires a password."""


class PDFPageLimitError(Exception):
    """Raised when a PDF contains more pages than the application allows."""


def extract_pdf_text(pdf_bytes: bytes, filename: str) -> DocumentExtractionResponse:
    """Extract text page by page without depending on FastAPI or the filesystem."""
    if not pdf_bytes:
        raise InvalidPDFError

    try:
        document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise InvalidPDFError from exc

    try:
        if document.needs_pass:
            raise EncryptedPDFError

        page_count = document.page_count
        if page_count > MAX_PDF_PAGES:
            raise PDFPageLimitError

        pages = [
            ExtractedPage(page_number=page_index + 1, text=document.load_page(page_index).get_text())
            for page_index in range(page_count)
        ]
        return DocumentExtractionResponse(
            filename=filename,
            page_count=page_count,
            pages=pages,
        )
    except (EncryptedPDFError, PDFPageLimitError):
        raise
    except Exception as exc:
        raise InvalidPDFError from exc
    finally:
        document.close()
