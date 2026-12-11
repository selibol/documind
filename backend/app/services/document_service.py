import asyncio
import hashlib
import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models import Document, DocumentStatus
from backend.app.services.storage.protocol import Storage


logger = logging.getLogger(__name__)


class DocumentServiceError(Exception):
    """Raised when the document bytes or database record cannot be stored."""


class DocumentService:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    async def create_document(
        self,
        session: AsyncSession,
        *,
        content: bytes,
        filename: str,
        file_type: str,
        mime_type: str,
        page_count: int,
    ) -> Document:
        """Store original bytes, then persist their metadata in one DB transaction."""
        document_id = uuid.uuid4()
        storage_key = str(document_id)
        document = Document(
            id=document_id,
            storage_key=storage_key,
            filename=filename,
            file_type=file_type,
            mime_type=mime_type,
            file_size=len(content),
            checksum=hashlib.sha256(content).hexdigest(),
            status=DocumentStatus.COMPLETED,
            page_count=page_count,
        )

        try:
            await asyncio.to_thread(self.storage.save, storage_key, content)
        except Exception as exc:
            raise DocumentServiceError("Unable to store document bytes") from exc

        try:
            async with session.begin():
                session.add(document)
                await session.flush()
        except Exception as exc:
            try:
                await asyncio.to_thread(self.storage.delete, storage_key)
            except Exception as cleanup_error:
                # Do not log the storage key, exception text, DB error, or file data.
                logger.error(
                    "Document storage cleanup failed after a database error "
                    "(cleanup_error_type=%s)",
                    type(cleanup_error).__name__,
                )
            raise DocumentServiceError("Unable to create document record") from exc

        return document
