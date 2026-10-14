from datetime import date
from pathlib import Path
from typing import Any

import pyarrow as pa

from kenya_lakehouse.metadata.manifest import FileRecord, Manifest

LINEAGE_FIELDS = [
    pa.field("_source", pa.string()),
    pa.field("_dataset", pa.string()),
    pa.field("_raw_run", pa.string()),
    pa.field("_raw_file", pa.string()),
    pa.field("_raw_page", pa.int32()),
    pa.field("_raw_row", pa.int32()),
    pa.field("_raw_sha256", pa.string()),
    pa.field("_retrieved_at", pa.timestamp("us", tz="UTC")),
    pa.field("_source_last_updated", pa.date32()),  # null when the source has no usable date
    pa.field("_pipeline_version", pa.string()),
    pa.field("_git_sha", pa.string()),
]


def lineage_values(
    raw_dir: Path,
    manifest: Manifest,
    rec: FileRecord,
    *,
    source_last_updated: date | None,
    pipeline_version: str,
    git_sha: str | None,
    raw_page: int | None = None,
) -> dict[str, Any]:
    """Everything except _raw_row, which only the parser knows."""
    return {
        "_source": manifest.source,
        "_dataset": manifest.dataset,
        "_raw_run": raw_dir.name.removeprefix("retrieved_at="),
        "_raw_file": rec.filename,
        "_raw_page": raw_page,
        "_raw_sha256": rec.sha256,
        "_retrieved_at": manifest.retrieved_at,
        "_source_last_updated": source_last_updated,
        "_pipeline_version": pipeline_version,
        "_git_sha": git_sha,
    }
