import hashlib

import pymupdf
import pytest
from fastapi.testclient import TestClient

import backend.app.api.routes.documents as documents_route
import backend.app.services.pdf_text_extractor as legacy_pdf_facade
from backend.app.db.session import get_db
from backend.app.models import DocumentStatus
from backend.app.schemas.common_document import (
    CommonDocument,
    DocumentElement,
    DocumentMetadata,
    ElementSource,
)
from backend.app.api.routes.documents import MAX_FILE_SIZE_BYTES
from backend.app.main import app
from backend.app.services.document_service import DocumentService
from backend.app.services.pdf_text_extractor import extract_pdf_text
from backend.app.services.storage.local import LocalStorage

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate_document_persistence(monkeypatch, tmp_path):
    class FakeSession:
        def __init__(self):
            self.documents = []

        def begin(self):
            session = self

            class Transaction:
                async def __aenter__(self):
                    return None

                async def __aexit__(self, exception_type, _exception, _traceback):
                    if exception_type is not None:
                        session.documents.clear()

            return Transaction()

        def add(self, document):
            self.documents.append(document)

        async def flush(self):
            return None

    session = FakeSession()
    storage = LocalStorage(tmp_path / "documents")
    previous_override = app.dependency_overrides.get(get_db)
    had_previous_override = get_db in app.dependency_overrides

    async def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(documents_route, "document_service", DocumentService(storage))
    try:
        yield session, storage
    finally:
        if had_previous_override:
            app.dependency_overrides[get_db] = previous_override
        else:
            app.dependency_overrides.pop(get_db, None)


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


def test_successful_upload_persists_document_without_changing_response(isolate_document_persistence):
    session, storage = isolate_document_persistence
    content = make_pdf(["Persisted PDF"])

    response = upload_pdf("persisted.pdf", content)

    assert response.status_code == 200
    assert set(response.json()) == {"filename", "page_count", "pages"}
    assert response.json()["filename"] == "persisted.pdf"
    assert len(session.documents) == 1
    document = session.documents[0]
    assert storage.read(document.storage_key) == content
    assert document.checksum == hashlib.sha256(content).hexdigest()
    assert document.filename == "persisted.pdf"
    assert document.file_type == "pdf"
    assert document.mime_type == "application/pdf"
    assert document.page_count == 1
    assert document.status is DocumentStatus.COMPLETED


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
