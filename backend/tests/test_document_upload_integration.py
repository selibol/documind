import asyncio
import hashlib
import os
import uuid
from pathlib import Path

import pymupdf
import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import backend.app.api.routes.documents as documents_route
from backend.app.db.session import get_db
from backend.app.main import app
from backend.app.models import Document
from backend.app.services.document_service import DocumentService
from backend.app.services.storage.local import LocalStorage


PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEST_DATABASE_ENV = "DOCUMIND_TEST_DATABASE_URL"
EXPECTED_TEST_DATABASE = "documind_test"


@pytest.fixture
def integration_setup(monkeypatch, tmp_path):
    database_url_value = os.environ.get(TEST_DATABASE_ENV)
    if not database_url_value:
        pytest.skip(
            f"Set {TEST_DATABASE_ENV} to an async PostgreSQL URL for the dedicated "
            f"{EXPECTED_TEST_DATABASE!r} database to run this integration test."
        )

    try:
        database_url = make_url(database_url_value)
    except Exception:
        pytest.fail(f"{TEST_DATABASE_ENV} is not a valid SQLAlchemy URL.", pytrace=False)

    if database_url.drivername != "postgresql+asyncpg":
        pytest.fail(f"{TEST_DATABASE_ENV} must use postgresql+asyncpg.", pytrace=False)
    if database_url.database != EXPECTED_TEST_DATABASE:
        pytest.fail(
            f"Refusing to run integration test: database must be named "
            f"{EXPECTED_TEST_DATABASE!r}.",
            pytrace=False,
        )

    test_engine = create_async_engine(
        database_url,
        hide_parameters=True,
        poolclass=NullPool,
    )
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    storage_root = tmp_path / "storage"
    storage = LocalStorage(storage_root)
    service = DocumentService(storage)
    previous_service = documents_route.document_service
    previous_override = app.dependency_overrides.get(get_db)
    had_previous_override = get_db in app.dependency_overrides

    async def verify_database_is_ready() -> None:
        try:
            async with test_engine.connect() as connection:
                database_name = await connection.scalar(text("SELECT current_database()"))
                current_revision = await connection.run_sync(
                    lambda sync_connection: MigrationContext.configure(
                        sync_connection
                    ).get_current_revision()
                )
        except Exception as exc:
            pytest.fail(
                "Unable to connect to the dedicated integration database or read its "
                f"migration state ({type(exc).__name__}). Check PostgreSQL access and "
                "apply migrations to documind_test before running integration tests.",
                pytrace=False,
            )

        if database_name != EXPECTED_TEST_DATABASE:
            pytest.fail(
                "Connected PostgreSQL database does not match the required "
                f"{EXPECTED_TEST_DATABASE!r} name.",
                pytrace=False,
            )

        alembic_config = Config(str(PROJECT_ROOT / "alembic.ini"))
        migration_heads = ScriptDirectory.from_config(alembic_config).get_heads()
        if len(migration_heads) != 1 or current_revision != migration_heads[0]:
            pytest.fail(
                "documind_test schema is not at the current Alembic head; apply its "
                "existing migrations before running integration tests. The test does "
                "not alter the schema.",
                pytrace=False,
            )

    async def override_get_db():
        async with session_factory() as session:
            yield session

    setup = {
        "session_factory": session_factory,
        "storage": storage,
        "storage_root": storage_root,
        "client": TestClient(app),
        "filename": None,
    }

    try:
        asyncio.run(verify_database_is_ready())
        app.dependency_overrides[get_db] = override_get_db
        documents_route.document_service = service
        yield setup
    finally:
        try:
            # The unique filename identifies only the row created by this test.
            # The storage root is also unique to this test and starts empty.
            filename = setup["filename"]
            if filename is not None:
                asyncio.run(
                    _cleanup_test_document(
                        session_factory,
                        storage,
                        storage_root,
                        filename,
                        initial_storage_files=set(),
                    )
                )
        finally:
            if had_previous_override:
                app.dependency_overrides[get_db] = previous_override
            else:
                app.dependency_overrides.pop(get_db, None)
            documents_route.document_service = previous_service
            asyncio.run(test_engine.dispose())


async def _cleanup_test_document(
    session_factory,
    storage: LocalStorage,
    storage_root: Path,
    filename: str,
    initial_storage_files: set[Path],
) -> None:
    async with session_factory() as session:
        result = await session.execute(select(Document).where(Document.filename == filename))
        documents = list(result.scalars())
        for document in documents:
            if await asyncio.to_thread(storage.exists, document.storage_key):
                await asyncio.to_thread(storage.delete, document.storage_key)
            await session.delete(document)
        if documents:
            await session.commit()

    # A failed request could leave a storage object before the DB record exists.
    # Only files created under this test's fresh, private tmp_path are considered.
    if storage_root.exists():
        for path in storage_root.rglob("*"):
            if path.is_file() and path not in initial_storage_files:
                key = path.relative_to(storage_root).as_posix()
                await asyncio.to_thread(storage.delete, key)


def _make_pdf() -> bytes:
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "DocuMind PostgreSQL integration check")
    content = pdf.tobytes()
    pdf.close()
    return content


@pytest.mark.integration
def test_pdf_upload_persists_document_and_original_file(integration_setup):
    filename = f"integration-{uuid.uuid4()}.pdf"
    integration_setup["filename"] = filename
    content = _make_pdf()
    expected_checksum = hashlib.sha256(content).hexdigest()

    with integration_setup["client"] as client:
        response = client.post(
            "/api/v1/documents/extract",
            files={"file": (filename, content, "application/pdf")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"filename", "page_count", "pages"}
    assert payload == {
        "filename": filename,
        "page_count": 1,
        "pages": [
            {"page_number": 1, "text": "DocuMind PostgreSQL integration check\n"}
        ],
    }

    async def read_and_check_record():
        async with integration_setup["session_factory"]() as session:
            result = await session.execute(
                select(Document).where(Document.filename == filename)
            )
            return result.scalar_one()

    document = asyncio.run(read_and_check_record())
    assert document.file_size == len(content)
    assert document.checksum == expected_checksum
    assert document.storage_key
    assert not Path(document.storage_key).is_absolute()
    assert asyncio.run(
        asyncio.to_thread(
            integration_setup["storage"].read,
            document.storage_key,
        )
    ) == content
