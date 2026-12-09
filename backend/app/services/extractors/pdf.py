import pymupdf

from backend.app.schemas.common_document import (
    CommonDocument,
    DocumentElement,
    DocumentMetadata,
    ElementSource,
    ElementType,
)

MAX_PDF_PAGES = 100


class InvalidPDFError(Exception):
    """Raised when the supplied bytes cannot be opened as a PDF."""


class EncryptedPDFError(Exception):
    """Raised when a PDF requires a password."""


class PDFPageLimitError(Exception):
    """Raised when a PDF contains more pages than the application allows."""


class PDFExtractor:
    format_name = "pdf"

    def extract(self, content: bytes, metadata: DocumentMetadata) -> CommonDocument:
        if not content:
            raise InvalidPDFError

        try:
            document = pymupdf.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise InvalidPDFError from exc

        try:
            if document.needs_pass:
                raise EncryptedPDFError

            page_count = document.page_count
            if page_count > MAX_PDF_PAGES:
                raise PDFPageLimitError

            elements = [
                DocumentElement(
                    element_index=page_index,
                    element_type=ElementType.UNKNOWN,
                    content=document.load_page(page_index).get_text(),
                    source=ElementSource(
                        page_number=page_index + 1,
                        locator={"page_index": page_index},
                    ),
                )
                for page_index in range(page_count)
            ]

            pdf_metadata = {
                key: value
                for key, value in (document.metadata or {}).items()
                if value not in (None, "")
            }
            title = pdf_metadata.pop("title", None) or metadata.title
            properties = {
                **metadata.properties,
                "page_count": page_count,
                "pdf_metadata": pdf_metadata,
            }

            return CommonDocument(
                metadata=DocumentMetadata(
                    filename=metadata.filename,
                    format=self.format_name,
                    media_type=metadata.media_type or "application/pdf",
                    size_bytes=metadata.size_bytes if metadata.size_bytes is not None else len(content),
                    title=title,
                    properties=properties,
                ),
                elements=elements,
            )
        except (EncryptedPDFError, PDFPageLimitError):
            raise
        except Exception as exc:
            raise InvalidPDFError from exc
        finally:
            document.close()
