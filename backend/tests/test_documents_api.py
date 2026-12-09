import pymupdf
from fastapi.testclient import TestClient

import backend.app.api.routes.documents as documents_route
import backend.app.services.pdf_text_extractor as legacy_pdf_facade
from backend.app.schemas.common_document import (
    CommonDocument,
    DocumentElement,
    DocumentMetadata,
    ElementSource,
)
from backend.app.api.routes.documents import MAX_FILE_SIZE_BYTES
from backend.app.main import app
from backend.app.services.pdf_text_extractor import extract_pdf_text

client = TestClient(app)


def make_pdf(page_texts: list[str]) -> bytes:
    document = pymupdf.open()
    for text in page_texts:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def upload_pdf(filename: str, content: bytes):
    return client.post(
        "/api/v1/documents/extract",
        files={"file": (filename, content, "application/pdf")},
    )


def test_extract_endpoint_returns_contract_for_multiple_pages():
    response = upload_pdf("example.pdf", make_pdf(["First page", "Second page"]))

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"filename", "page_count", "pages"}
    assert isinstance(payload["filename"], str)
    assert isinstance(payload["page_count"], int)
    assert isinstance(payload["pages"], list)
    assert all(set(page) == {"page_number", "text"} for page in payload["pages"])
    assert all(isinstance(page["page_number"], int) for page in payload["pages"])
    assert all(isinstance(page["text"], str) for page in payload["pages"])
    assert payload == {
        "filename": "example.pdf",
        "page_count": 2,
        "pages": [
            {"page_number": 1, "text": "First page\n"},
            {"page_number": 2, "text": "Second page\n"},
        ],
    }


def test_extract_endpoint_matches_legacy_facade_for_blank_pages():
    filename = "blank-pages.pdf"
    content = make_pdf(["", "Middle page", ""])

    response = upload_pdf(filename, content)
    legacy_response = extract_pdf_text(content, filename)

    assert response.status_code == 200
    assert response.json() == legacy_response.model_dump()
    assert response.json()["page_count"] == 3
    assert [page["page_number"] for page in response.json()["pages"]] == [1, 2, 3]
    assert [page["text"] for page in response.json()["pages"]] == ["", "Middle page\n", ""]


def test_extract_route_uses_ingestion_service_not_legacy_facade(monkeypatch):
    filename = "adapter.pdf"
    content = make_pdf(["ignored by the adapter test"])
    common_document = CommonDocument(
        metadata=DocumentMetadata(
            filename=filename,
            format="pdf",
            properties={"page_count": 1},
        ),
        elements=[
            DocumentElement(
                element_index=0,
                content="From ingestion service\n",
                source=ElementSource(page_number=1),
            )
        ],
    )
    calls = []

    def fake_ingest(pdf_bytes: bytes, filename: str, media_type: str | None):
        calls.append((pdf_bytes, filename, media_type))
        return common_document

    def fail_if_legacy_facade_is_called(*args, **kwargs):
        pytest.fail("The route must call DocumentIngestionService, not extract_pdf_text directly")

    monkeypatch.setattr(documents_route.ingestion_service, "ingest", fake_ingest)
    monkeypatch.setattr(legacy_pdf_facade, "extract_pdf_text", fail_if_legacy_facade_is_called)

    response = upload_pdf(filename, content)

    assert response.status_code == 200
    assert response.json() == {
        "filename": filename,
        "page_count": 1,
        "pages": [{"page_number": 1, "text": "From ingestion service\n"}],
    }
    assert calls == [(content, filename, "application/pdf")]


def test_extract_endpoint_accepts_textless_pdf():
    response = upload_pdf("blank.pdf", make_pdf([""]))

    assert response.status_code == 200
    assert response.json()["pages"] == [{"page_number": 1, "text": ""}]


def test_extract_endpoint_rejects_empty_file():
    response = upload_pdf("empty.pdf", b"")

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is empty."


def test_extract_endpoint_rejects_non_pdf_and_corrupted_pdf():
    response = upload_pdf("not-a-pdf.pdf", b"not a pdf")

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is not a valid PDF."
    assert "no objects found" not in response.text.lower()


def test_extract_endpoint_rejects_corrupted_file_with_pdf_signature():
    response = upload_pdf("corrupted.pdf", b"%PDF-1.7\nnot a valid document")

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is not a valid PDF."


def test_extract_endpoint_rejects_encrypted_pdf():
    document = pymupdf.open()
    document.new_page()
    encrypted_pdf = document.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret",
        owner_pw="owner",
    )
    document.close()

    response = upload_pdf("encrypted.pdf", encrypted_pdf)

    assert response.status_code == 400
    assert response.json()["detail"] == "Password-protected PDFs are not supported."


def test_extract_endpoint_rejects_upload_over_10_mb():
    response = upload_pdf("large.pdf", b"x" * (MAX_FILE_SIZE_BYTES + 1))

    assert response.status_code == 413
    assert response.json()["detail"] == "File must be 10 MB or smaller."


def test_extract_endpoint_accepts_file_at_configured_size_limit(monkeypatch):
    content = make_pdf(["At the limit"])
    monkeypatch.setattr(documents_route, "MAX_FILE_SIZE_BYTES", len(content))

    response = upload_pdf("at-limit.pdf", content)

    assert response.status_code == 200
    assert response.json()["page_count"] == 1


def test_extract_endpoint_rejects_more_than_100_pages():
    document = pymupdf.open()
    for _ in range(101):
        document.new_page()
    pdf_bytes = document.tobytes()
    document.close()

    response = upload_pdf("too-many-pages.pdf", pdf_bytes)

    assert response.status_code == 400
    assert response.json()["detail"] == "PDF cannot contain more than 100 pages."


def test_extract_endpoint_requires_file_field():
    response = client.post("/api/v1/documents/extract")

    assert response.status_code == 422


def test_extract_endpoint_allows_configured_frontend_origin():
    response = client.options(
        "/api/v1/documents/extract",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
