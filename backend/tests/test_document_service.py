import hashlib
import uuid

import pytest

from backend.app.models import DocumentStatus
from backend.app.services.document_service import DocumentService, DocumentServiceError
from backend.app.services.storage.local import LocalStorage


class FakeAsyncSession:
    def __init__(self, flush_error: Exception | None = None) -> None:
        self.flush_error = flush_error
        self.documents = []
        self.transaction_started = False
        self.committed = False
        self.rolled_back = False

    def begin(self):
        session = self

        class Transaction:
            async def __aenter__(self):
                session.transaction_started = True

            async def __aexit__(self, exception_type, _exception, _traceback):
                if exception_type is None:
                    session.committed = True
                else:
                    session.rolled_back = True
                    session.documents.clear()

        return Transaction()

    def add(self, document):
        self.documents.append(document)

    async def flush(self):
        if self.flush_error is not None:
            raise self.flush_error


class FailingSaveStorage:
    def save(self, _key, _content):
        raise OSError("storage unavailable")

    def read(self, _key):
        raise NotImplementedError

    def delete(self, _key):
        raise NotImplementedError

    def exists(self, _key):
        return False


class FailingCleanupStorage:
    def __init__(self):
        self.saved = {}

    def save(self, key, content):
        self.saved[key] = content

    def read(self, key):
        return self.saved[key]

    def delete(self, _key):
        raise OSError("cleanup error includes forbidden file bytes")

    def exists(self, key):
        return key in self.saved


@pytest.mark.asyncio
async def test_create_document_saves_file_and_commits_document_record(tmp_path):
    content = b"original PDF bytes"
    storage = LocalStorage(tmp_path)
    session = FakeAsyncSession()
    service = DocumentService(storage)

    document = await service.create_document(
        session,
        content=content,
        filename="lesson.pdf",
        file_type="pdf",
        mime_type="application/pdf",
        page_count=3,
    )

    assert storage.read(document.storage_key) == content
    assert document.checksum == hashlib.sha256(content).hexdigest()
    assert document.file_size == len(content)
    assert document.filename == "lesson.pdf"
    assert document.file_type == "pdf"
    assert document.mime_type == "application/pdf"
    assert document.page_count == 3
    assert document.status is DocumentStatus.COMPLETED
    assert isinstance(document.id, uuid.UUID)
    assert document.storage_key == str(document.id)
    assert session.documents == [document]
    assert session.transaction_started is True
    assert session.committed is True
    assert session.rolled_back is False


@pytest.mark.asyncio
async def test_storage_failure_does_not_start_database_transaction():
    session = FakeAsyncSession()
    service = DocumentService(FailingSaveStorage())

    with pytest.raises(DocumentServiceError, match="Unable to store document bytes"):
        await service.create_document(
            session,
            content=b"file bytes",
            filename="file.pdf",
            file_type="pdf",
            mime_type="application/pdf",
            page_count=1,
        )

    assert session.transaction_started is False
    assert session.documents == []


@pytest.mark.asyncio
async def test_database_failure_rolls_back_and_deletes_saved_file(tmp_path):
    storage = LocalStorage(tmp_path)
    session = FakeAsyncSession(flush_error=RuntimeError("database failure"))
    service = DocumentService(storage)

    with pytest.raises(DocumentServiceError, match="Unable to create document record"):
        await service.create_document(
            session,
            content=b"file bytes",
            filename="file.pdf",
            file_type="pdf",
            mime_type="application/pdf",
            page_count=1,
        )

    assert session.rolled_back is True
    assert session.documents == []
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_cleanup_failure_is_logged_without_sensitive_details(caplog):
    secret_content = b"PRIVATE FILE CONTENT"
    storage = FailingCleanupStorage()
    session = FakeAsyncSession(flush_error=RuntimeError("database password=DO_NOT_LOG"))
    service = DocumentService(storage)

    with pytest.raises(DocumentServiceError):
        await service.create_document(
            session,
            content=secret_content,
            filename="private.pdf",
            file_type="pdf",
            mime_type="application/pdf",
            page_count=1,
        )

    assert "Document storage cleanup failed" in caplog.text
    assert "OSError" in caplog.text
    assert "DO_NOT_LOG" not in caplog.text
    assert "PRIVATE FILE CONTENT" not in caplog.text
    assert "private.pdf" not in caplog.text


@pytest.mark.asyncio
async def test_storage_keys_are_unique_for_separate_documents(tmp_path):
    storage = LocalStorage(tmp_path)
    session = FakeAsyncSession()
    service = DocumentService(storage)

    first = await service.create_document(
        session,
        content=b"first",
        filename="same.pdf",
        file_type="pdf",
        mime_type="application/pdf",
        page_count=1,
    )
    second = await service.create_document(
        session,
        content=b"second",
        filename="same.pdf",
        file_type="pdf",
        mime_type="application/pdf",
        page_count=1,
    )

    assert first.storage_key != second.storage_key
    assert storage.read(first.storage_key) == b"first"
    assert storage.read(second.storage_key) == b"second"
