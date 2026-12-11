import asyncio

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db
from backend.app.schemas.common_document import CommonDocument
from backend.app.schemas.document import DocumentExtractionResponse, ExtractedPage
from backend.app.services.document_service import DocumentService, DocumentServiceError
from backend.app.services.document_ingestion import (
    DocumentIngestionService,
    DocumentTooLargeError,
    EmptyDocumentError,
    UnsupportedDocumentFormatError,
)
from backend.app.services.pdf_text_extractor import (
    EncryptedPDFError,
    InvalidPDFError,
    MAX_PDF_PAGES,
    PDFPageLimitError,
)
from backend.app.services.storage.local import LocalStorage

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024
UPLOAD_READ_CHUNK_BYTES = 64 * 1024
ingestion_service = DocumentIngestionService()
document_service = DocumentService(storage=LocalStorage())


def _read_limited_upload(file: UploadFile) -> bytes:
    """Read at most one byte beyond the limit so oversized files are rejected."""
    if file.size is not None and file.size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File must be 10 MB or smaller.")

    content = bytearray()
    while True:
        bytes_left_to_check = MAX_FILE_SIZE_BYTES + 1 - len(content)
        chunk = file.file.read(min(UPLOAD_READ_CHUNK_BYTES, bytes_left_to_check))
        if not chunk:
            break

        content.extend(chunk)
        if len(content) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(status_code=413, detail="File must be 10 MB or smaller.")

    return bytes(content)


def _to_extraction_response(document: CommonDocument) -> DocumentExtractionResponse:
    """Adapt the common model to the unchanged page-based API response."""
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
            ExtractedPage(page_number=number, text=text_by_page.get(number, ""))
            for number in range(1, page_count + 1)
        ],
    )


@router.post("/extract", response_model=DocumentExtractionResponse)
async def extract_document(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_db),
) -> DocumentExtractionResponse:
    try:
        if file.size == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        pdf_bytes = await asyncio.to_thread(_read_limited_upload, file)
        if not pdf_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        try:
            document = await asyncio.to_thread(
                ingestion_service.ingest,
                pdf_bytes,
                filename=file.filename or "document.pdf",
                media_type=file.content_type,
            )
        except EmptyDocumentError:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.") from None
        except DocumentTooLargeError:
            raise HTTPException(status_code=413, detail="File must be 10 MB or smaller.") from None
        except UnsupportedDocumentFormatError:
            raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.") from None
        except InvalidPDFError:
            raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.") from None
        except EncryptedPDFError:
            raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.") from None
        except PDFPageLimitError:
            raise HTTPException(
                status_code=400,
                detail=f"PDF cannot contain more than {MAX_PDF_PAGES} pages.",
            ) from None

        try:
            await document_service.create_document(
                session,
                content=pdf_bytes,
                filename=document.metadata.filename,
                file_type=document.metadata.format,
                mime_type=document.metadata.media_type or "application/pdf",
                page_count=document.metadata.properties["page_count"],
            )
        except DocumentServiceError:
            raise HTTPException(
                status_code=500,
                detail="Unable to store document.",
            ) from None

        return _to_extraction_response(document)
    finally:
        file.file.close()
