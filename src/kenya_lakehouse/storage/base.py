"""Lakehouse storage abstraction protocol and store factory."""

from typing import Protocol, runtime_checkable


@runtime_checkable
class LakeStore(Protocol):
    """Protocol defining lakehouse object/file storage operations."""

    def write_run(
        self,
        prefix: str,
        files: dict[str, bytes],
        manifest_filename: str = "_manifest.json",
    ) -> str:
        """Atomically publish a run prefix containing the provided files.

        Returns the published run URI or path string.
        """
        ...

    def list_runs(self, prefix: str, manifest_filename: str = "_manifest.json") -> list[str]:
        """List completed run identifiers under prefix in ascending order.

        Incomplete runs missing the manifest marker MUST be excluded.
        """
        ...

    def read_bytes(self, path: str) -> bytes:
        """Read all bytes from the given relative path or key."""
        ...

    def exists(self, path: str) -> bool:
        """Return True if the specified path, key, or prefix exists."""
        ...
