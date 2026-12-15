import ntpath
import os
import re
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile, TemporaryFile
from typing import BinaryIO

from app.storage.base import StorageBackend


_KEY_COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class LocalStorage(StorageBackend):
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        parts = key.split("/")
        if any(
            not _KEY_COMPONENT.fullmatch(part) or ntpath.isreserved(part)
            for part in parts
        ):
            raise ValueError("Invalid storage key")

        path = self.root.joinpath(*parts)
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root) or path != resolved:
            raise ValueError("Storage key must resolve directly inside the storage root")
        return path

    def save(self, key: str, source: BinaryIO) -> None:
        target = self._path_for(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = NamedTemporaryFile(
            mode="wb", prefix=".hallmark-", dir=target.parent, delete=False,
        )
        staged = Path(temporary.name)
        try:
            with temporary:
                copyfileobj(source, temporary, length=64 * 1024)
                temporary.flush()
                os.fsync(temporary.fileno())
            staged.replace(target)
        finally:
            staged.unlink(missing_ok=True)

    def read(self, key: str) -> BinaryIO:
        return self._path_for(key).open("rb")

    def delete(self, key: str) -> None:
        self._path_for(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._path_for(key).is_file()

    def probe(self) -> None:
        with TemporaryFile(mode="w+b", dir=self.root) as temporary:
            temporary.write(b"1")
            temporary.flush()
