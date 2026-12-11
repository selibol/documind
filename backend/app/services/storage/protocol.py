from typing import Protocol


class StorageObjectNotFoundError(FileNotFoundError):
    """Raised when a requested storage object does not exist."""


class Storage(Protocol):
    """Framework-independent contract for storing opaque file bytes by key."""

    def save(self, key: str, content: bytes) -> None:
        """Store content at a relative storage key, replacing any existing object."""
        ...

    def read(self, key: str) -> bytes:
        """Return the complete content stored at key."""
        ...

    def delete(self, key: str) -> None:
        """Delete the object at key."""
        ...

    def exists(self, key: str) -> bool:
        """Return whether a file exists at key."""
        ...
