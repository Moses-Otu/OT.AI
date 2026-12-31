"""Keeps original files unchanged. This is the development version, which uses a local folder."""

import uuid

from app.core import settings


def save(tenant_id: uuid.UUID, sha256: str, content: bytes) -> str:
    """Stores the file under its hash and returns the storage key."""
    key = f"{tenant_id}/{sha256}"
    path = settings.FILE_STORAGE_DIR / key
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return key


def read(key: str) -> bytes:
    return (settings.FILE_STORAGE_DIR / key).read_bytes()
