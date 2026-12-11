import uuid
from datetime import timedelta

from sqlalchemy import BigInteger, DateTime, Integer, String, UniqueConstraint, Uuid

from backend.app.db.base import Base
from backend.app.models import Document, DocumentStatus


def test_document_is_registered_in_base_metadata():
    assert Base.metadata.tables["documents"] is Document.__table__


def test_document_columns_have_expected_types_and_nullability():
    columns = Document.__table__.columns

    assert isinstance(columns.id.type, Uuid)
    assert columns.id.primary_key is True
    assert columns.id.nullable is False
    assert isinstance(columns.storage_key.type, String)
    assert columns.storage_key.type.length == 512
    assert columns.storage_key.nullable is False
    assert isinstance(columns.filename.type, String)
    assert columns.filename.nullable is False
    assert isinstance(columns.file_type.type, String)
    assert columns.file_type.nullable is False
    assert isinstance(columns.mime_type.type, String)
    assert columns.mime_type.nullable is False
    assert isinstance(columns.file_size.type, BigInteger)
    assert columns.file_size.nullable is False
    assert isinstance(columns.checksum.type, String)
    assert columns.checksum.type.length == 64
    assert columns.checksum.nullable is False
    assert isinstance(columns.page_count.type, Integer)
    assert columns.page_count.nullable is True
    assert isinstance(columns.created_at.type, DateTime)
    assert columns.created_at.type.timezone is True
    assert isinstance(columns.updated_at.type, DateTime)
    assert columns.updated_at.type.timezone is True


def test_document_status_is_controlled_and_defaults_to_pending():
    status_column = Document.__table__.columns.status

    assert set(status_column.type.enums) == {
        "pending",
        "processing",
        "completed",
        "failed",
    }
    assert status_column.type.native_enum is False
    assert status_column.type.create_constraint is True
    assert status_column.default.arg is DocumentStatus.PENDING


def test_document_defaults_are_application_side_and_timezone_aware():
    columns = Document.__table__.columns

    assert callable(columns.id.default.arg)
    assert isinstance(columns.id.default.arg(None), uuid.UUID)
    for column in (columns.created_at, columns.updated_at):
        generated = column.default.arg(None)
        assert generated.tzinfo is not None
        assert generated.utcoffset() == timedelta(0)

    assert callable(columns.updated_at.onupdate.arg)


def test_only_checksum_has_an_explicit_lookup_index():
    indexes = {index.name: {column.name for column in index.columns} for index in Document.__table__.indexes}

    assert indexes == {"ix_documents_checksum": {"checksum"}}


def test_storage_key_is_unique():
    constraints = {
        constraint.name: constraint
        for constraint in Document.__table__.constraints
        if isinstance(constraint, UniqueConstraint)
    }

    assert set(constraints) == {"uq_documents_storage_key"}
    assert [column.name for column in constraints["uq_documents_storage_key"].columns] == ["storage_key"]
