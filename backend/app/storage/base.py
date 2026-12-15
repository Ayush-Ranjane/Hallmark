from typing import BinaryIO, Protocol


class StorageBackend(Protocol):
    """Private objects addressed by relative, provider-neutral keys."""

    def save(self, key: str, source: BinaryIO) -> None:
        """Store bytes from the source's current position, replacing an existing key."""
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
        """Raise if the storage backend cannot accept a write."""
        ...
