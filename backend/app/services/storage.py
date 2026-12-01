"""File storage behind a small protocol (ADR-7).

Business code only knows storage *keys* such as `places/<place_id>/<media_id>/md.webp`. Keys are always generated
by the server (uuids); no client-supplied filename ever reaches a path, which rules out path traversal.
`LocalStorage` writes under MEDIA_DIR; an object-store implementation could replace it in one place.
"""

import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Protocol

from app.core.config import Settings


class Storage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...

    def delete_prefix(self, prefix: str) -> None: ...

    def url(self, key: str) -> str: ...


class LocalFileStorage:
    file_mode = 0o600

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if path == self.root or not path.is_relative_to(
            self.root
        ):  # defence in depth: keys are server-generated anyway
            raise ValueError("Storage key escapes the media directory.")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            tmp = Path(temp.name)
        try:
            tmp.write_bytes(data)
            tmp.chmod(self.file_mode)
            tmp.replace(path)  # atomic: readers never see half-written files
        finally:
            tmp.unlink(missing_ok=True)

    def delete_prefix(self, prefix: str) -> None:
        path = self._path(prefix)
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


class LocalStorage(LocalFileStorage):
    file_mode = 0o644  # nginx reads the public volume as a different user.

    def __init__(self, root: str | Path, base_url: str) -> None:
        super().__init__(root)
        self.base_url = base_url.rstrip("/")

    def url(self, key: str) -> str:
        return f"{self.base_url}/{key}"


class PrivateStorage(LocalFileStorage):
    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()


def get_private_storage(settings: Settings) -> PrivateStorage:
    public_root = Path(settings.media_dir).resolve()
    private = PrivateStorage(settings.private_media_dir)
    if private.root.is_relative_to(public_root) or public_root.is_relative_to(private.root):
        raise ValueError("Public and private media directories must have disjoint roots.")
    return private


def get_storage(settings: Settings) -> Storage:
    return LocalStorage(settings.media_dir, settings.media_url)
