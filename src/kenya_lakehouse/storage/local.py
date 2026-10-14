"""Local filesystem implementation of LakeStore using atomic staged directories."""

from pathlib import Path

from kenya_lakehouse.common.fs import staged_dir


class LocalStore:
    """LakeStore backed by a local filesystem directory."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()

    def write_run(
        self,
        prefix: str,
        files: dict[str, bytes],
        manifest_filename: str = "_manifest.json",
    ) -> str:
        """Atomically write files into prefix directory using staged temp rename."""
        target_dir = self.root / prefix
        with staged_dir(target_dir) as tmp:
            # Write non-manifest files first
            for filename, content in files.items():
                if filename != manifest_filename:
                    (tmp / filename).write_bytes(content)
            # Write manifest file
            if manifest_filename in files:
                (tmp / manifest_filename).write_bytes(files[manifest_filename])
        return str(target_dir)

    def list_runs(self, prefix: str, manifest_filename: str = "_manifest.json") -> list[str]:
        """Return completed run folder names containing the manifest file."""
        parent = self.root / prefix
        if not parent.is_dir():
            return []
        completed = [
            item.name
            for item in parent.iterdir()
            if item.is_dir() and (item / manifest_filename).exists()
        ]
        return sorted(completed)

    def read_bytes(self, path: str) -> bytes:
        """Read bytes from a relative path within local root."""
        return (self.root / path).read_bytes()

    def exists(self, path: str) -> bool:
        """Return True if path exists relative to local root."""
        return (self.root / path).exists()
