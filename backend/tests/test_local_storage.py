import pytest

from backend.app.services.storage import LocalStorage, StorageObjectNotFoundError


def test_save_and_read_file(tmp_path):
    storage = LocalStorage(tmp_path / "documents")
    content = b"example document bytes"

    storage.save("file.pdf", content)

    assert storage.read("file.pdf") == content


def test_delete_removes_file(tmp_path):
    storage = LocalStorage(tmp_path)
    storage.save("file.pdf", b"contents")

    storage.delete("file.pdf")

    assert storage.exists("file.pdf") is False


def test_exists_reports_presence_and_absence(tmp_path):
    storage = LocalStorage(tmp_path)

    assert storage.exists("missing.pdf") is False
    storage.save("present.pdf", b"content")
    assert storage.exists("present.pdf") is True


def test_read_missing_file_raises_consistent_error(tmp_path):
    storage = LocalStorage(tmp_path)

    with pytest.raises(StorageObjectNotFoundError, match="Storage object not found"):
        storage.read("missing.pdf")


def test_delete_missing_file_raises_consistent_error(tmp_path):
    storage = LocalStorage(tmp_path)

    with pytest.raises(StorageObjectNotFoundError, match="Storage object not found"):
        storage.delete("missing.pdf")


def test_saving_existing_key_replaces_content(tmp_path):
    storage = LocalStorage(tmp_path)
    storage.save("file.pdf", b"first version")

    storage.save("file.pdf", b"replacement")

    assert storage.read("file.pdf") == b"replacement"
    assert list(tmp_path.rglob("*.tmp")) == []


def test_save_creates_nested_directories(tmp_path):
    storage = LocalStorage(tmp_path)

    storage.save("2026/12/document.pdf", b"nested content")

    assert (tmp_path / "2026" / "12").is_dir()
    assert storage.read("2026/12/document.pdf") == b"nested content"


@pytest.mark.parametrize(
    "key",
    [
        "../secret.txt",
        "../../secret.txt",
        "nested/../secret.txt",
        "/absolute/secret.txt",
        "C:/absolute/secret.txt",
        r"..\secret.txt",
        "nested//file.txt",
        "nested/./file.txt",
        "bad\x00key",
    ],
)
def test_path_traversal_and_non_normalized_keys_are_rejected(tmp_path, key):
    storage = LocalStorage(tmp_path / "documents")

    with pytest.raises(ValueError):
        storage.save(key, b"must not be written")

    assert not (tmp_path / "secret.txt").exists()


def test_empty_content_is_stored_as_empty_file(tmp_path):
    storage = LocalStorage(tmp_path)

    storage.save("empty.bin", b"")

    assert storage.exists("empty.bin") is True
    assert storage.read("empty.bin") == b""
    assert (tmp_path / "empty.bin").stat().st_size == 0


def test_failed_write_does_not_leave_partial_file_or_replace_existing_content(
    tmp_path,
    monkeypatch,
):
    storage = LocalStorage(tmp_path)
    storage.save("document.bin", b"original")

    def fail_after_partial_write(temp_path, content):
        temp_path.write_bytes(content[:4])
        raise OSError("simulated disk write failure")

    monkeypatch.setattr(storage, "_write_temp_file", fail_after_partial_write)

    with pytest.raises(OSError, match="simulated disk write failure"):
        storage.save("document.bin", b"replacement content")

    assert storage.read("document.bin") == b"original"
    assert list(tmp_path.rglob("*.tmp")) == []
