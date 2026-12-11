import os
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath

from backend.app.services.storage.protocol import StorageObjectNotFoundError


PROJECT_ROOT = Path(__file__).resolve().parents[4]


class LocalStorage:
    """Filesystem-backed storage using portable, root-relative keys.

    Saving an existing key atomically replaces its content (last writer wins).
    """

    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root).resolve() if root is not None else PROJECT_ROOT / "data" / "documents"

    def save(self, key: str, content: bytes) -> None:
        if not isinstance(content, bytes):
            raise TypeError("content must be bytes")

        target = self._path_for(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-resolve after creating parents so symlinks cannot redirect writes
        # outside the configured root.
        target = self._path_for(key)

        temp_path: Path | None = None
        try:
            file_descriptor, temp_name = tempfile.mkstemp(
                prefix=f".{target.name}.",
                suffix=".tmp",
                dir=target.parent,
            )
            temp_path = Path(temp_name)
            os.close(file_descriptor)
            self._write_temp_file(temp_path, content)
            os.replace(temp_path, target)
            temp_path = None
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def read(self, key: str) -> bytes:
        path = self._path_for(key)
        try:
            return path.read_bytes()
        except FileNotFoundError:
            raise StorageObjectNotFoundError(f"Storage object not found: {key}") from None

    def delete(self, key: str) -> None:
        path = self._path_for(key)
        try:
            path.unlink()
        except FileNotFoundError:
            raise StorageObjectNotFoundError(f"Storage object not found: {key}") from None

    def exists(self, key: str) -> bool:
        return self._path_for(key).is_file()

    def _path_for(self, key: str) -> Path:
        if not isinstance(key, str) or not key or "\x00" in key:
            raise ValueError("storage key must be a non-empty relative path")
        if "\\" in key:
            raise ValueError("storage keys must use '/' separators")

        posix_key = PurePosixPath(key)
        windows_key = PureWindowsPath(key)
        parts = key.split("/")
        if (
            posix_key.is_absolute()
            or windows_key.is_absolute()
            or windows_key.drive
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValueError("storage key must be a normalized relative path")

        path = self.root.joinpath(*posix_key.parts).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("storage key resolves outside the storage root")
        return path

    @staticmethod
    def _write_temp_file(path: Path, content: bytes) -> None:
        with path.open("wb") as temp_file:
            temp_file.write(content)
            temp_file.flush()
            os.fsync(temp_file.fileno())
