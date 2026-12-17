import ntpath
import re
from typing import BinaryIO, Protocol


_KEY_COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def validate_key(key: str) -> list[str]:
    parts = key.split("/")
    if any(not _KEY_COMPONENT.fullmatch(part) or ntpath.isreserved(part) for part in parts):
        raise ValueError("Invalid storage key")
    return parts


class StorageBackend(Protocol):
    """Private objects addressed by relative, provider-neutral keys."""

    def save(self, key: str, source: BinaryIO) -> None:
        """Store bytes from the source's current position."""
        ...

    def read(self, key: str) -> BinaryIO:
        """Open the stored bytes. The caller closes the returned stream."""
        ...

    def delete(self, key: str) -> None:
        """Remove the object if it exists."""
        ...

    def exists(self, key: str) -> bool:
        """Return whether the key names a stored object."""
        ...

    def probe(self) -> None:
        """Raise if the configured storage readiness check fails."""
        ...
