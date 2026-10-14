import logging
from pathlib import Path

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.config import ManualFileConfig
from kenya_lakehouse.ingestion.http import FetchedFile

log = logging.getLogger(__name__)


class ManualFileError(Exception):
    """Raised when manual file ingestion cannot proceed."""


def load_manual_file(cfg: ManualFileConfig, local_file: Path | None) -> list[FetchedFile]:
    if local_file is None:
        raise ManualFileError(
            f"Dataset {cfg.name!r} requires manual download. "
            f"Download the file from {cfg.source_url} and run:\n"
            f"  lakehouse ingest {cfg.name} --file <path>"
        )
    if not local_file.is_file():
        raise ManualFileError(f"Manual file not found at {local_file}")

    content = local_file.read_bytes()

    ext = local_file.suffix.lower()
    if ext == ".pdf" and not content.startswith(b"%PDF-"):
        raise ManualFileError(
            f"File {local_file} is not a valid PDF "
            "(magic bytes mismatch; possibly a saved HTML error page)"
        )
    if ext == ".xlsx" and not content.startswith(b"PK\x03\x04"):
        raise ManualFileError(
            f"File {local_file} is not a valid XLSX "
            "(magic bytes mismatch; possibly a saved HTML error page)"
        )

    actual_sha256 = sha256_bytes(content)
    if cfg.expected_sha256 is None:
        log.warning(
            "Dataset %r has no pinned expected_sha256. SHA-256 of %s: %s",
            cfg.name,
            local_file.name,
            actual_sha256,
        )
    elif actual_sha256 != cfg.expected_sha256:
        raise ManualFileError(
            f"SHA-256 mismatch for {local_file.name}: "
            f"expected {cfg.expected_sha256}, got {actual_sha256}"
        )

    return [
        FetchedFile(
            filename=cfg.filename,
            url=cfg.source_url,
            params={},
            status_code=None,
            content=content,
        )
    ]
