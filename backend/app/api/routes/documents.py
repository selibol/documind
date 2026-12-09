from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.app.schemas.document import DocumentExtractionResponse
from backend.app.services.pdf_text_extractor import (
    EncryptedPDFError,
    InvalidPDFError,
    MAX_PDF_PAGES,
    PDFPageLimitError,
    extract_pdf_text,
)

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024
UPLOAD_READ_CHUNK_BYTES = 64 * 1024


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


@router.post("/extract", response_model=DocumentExtractionResponse)
def extract_document(file: UploadFile = File(...)) -> DocumentExtractionResponse:
    try:
        if file.size == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        pdf_bytes = _read_limited_upload(file)
        if not pdf_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        try:
            return extract_pdf_text(pdf_bytes, filename=file.filename or "document.pdf")
        except InvalidPDFError:
            raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.") from None
        except EncryptedPDFError:
            raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.") from None
        except PDFPageLimitError:
            raise HTTPException(
                status_code=400,
                detail=f"PDF cannot contain more than {MAX_PDF_PAGES} pages.",
            ) from None
    finally:
        file.file.close()
