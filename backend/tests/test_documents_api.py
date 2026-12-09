import pymupdf
from fastapi.testclient import TestClient

from backend.app.api.routes.documents import MAX_FILE_SIZE_BYTES
from backend.app.main import app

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
    assert response.json() == {
        "filename": "example.pdf",
        "page_count": 2,
        "pages": [
            {"page_number": 1, "text": "First page\n"},
            {"page_number": 2, "text": "Second page\n"},
        ],
    }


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
