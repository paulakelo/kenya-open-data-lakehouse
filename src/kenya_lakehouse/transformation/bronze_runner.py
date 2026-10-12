import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import pyarrow.parquet as pq

from kenya_lakehouse.common.fs import staged_dir
from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.config import DatasetConfig
from kenya_lakehouse.ingestion.runner import latest_run
from kenya_lakehouse.metadata.manifest import (
    BronzeManifest,
    Manifest,
    current_git_sha,
    pipeline_version,
)
from kenya_lakehouse.transformation.worldbank_bronze import build_table
from kenya_lakehouse.validation.contract import (
    Contract,
    ContractViolation,
    check_freshness,
    validate_table,
)

log = logging.getLogger(__name__)


class RawIntegrityError(Exception):
    """A raw file no longer matches the hash recorded at ingestion."""


@dataclass(frozen=True)
class BronzeResult:
    status: Literal["built", "exists"]
    bronze_dir: Path
    rows: int


def _verify_raw_integrity(raw_dir: Path, manifest: Manifest) -> None:
    for rec in manifest.files:
        actual = sha256_bytes((raw_dir / rec.filename).read_bytes())
        if actual != rec.sha256:
            msg = f"{rec.filename}: hash {actual[:12]} != manifest {rec.sha256[:12]}"
            raise RawIntegrityError(msg)


def build_bronze(
    cfg: DatasetConfig, contract: Contract, lake_root: Path, *, now: datetime | None = None
) -> BronzeResult:
    now = now or datetime.now(UTC)
    latest = latest_run(lake_root / "raw" / cfg.source / cfg.name)
    if latest is None:
        raise FileNotFoundError(f"No raw runs for {cfg.name}; run `lakehouse ingest` first")
    raw_dir, manifest = latest

    raw_run = raw_dir.name.removeprefix("retrieved_at=")
    bronze_dir = lake_root / "bronze" / cfg.source / cfg.name / f"raw_run={raw_run}"
    if bronze_dir.exists():
        manifest_path = bronze_dir / "_bronze_manifest.json"
        existing = BronzeManifest.model_validate_json(manifest_path.read_text())
        log.info("bronze for raw run %s already exists; skipping", raw_run)
        return BronzeResult("exists", bronze_dir, existing.row_count)

    _verify_raw_integrity(raw_dir, manifest)

    version, sha = pipeline_version(), current_git_sha()
    table, source_last_updated = build_table(
        raw_dir, manifest, contract, pipeline_version=version, git_sha=sha
    )
    failures = validate_table(table, contract) + check_freshness(
        source_last_updated, now.date(), contract.max_source_age_days
    )
    if failures:
        raise ContractViolation(failures)  # nothing has been written yet

    with staged_dir(bronze_dir) as tmp:
        parquet_path = tmp / "part-0.parquet"
        pq.write_table(table, parquet_path, compression="zstd")
        bronze_manifest = BronzeManifest(
            dataset=cfg.name,
            raw_run=raw_run,
            contract_version=contract.version,
            row_count=table.num_rows,
            columns={f.name: str(f.type) for f in table.schema},
            parquet_sha256=sha256_bytes(parquet_path.read_bytes()),
            pipeline_version=version,
            git_sha=sha,
            built_at=now,
        )
        (tmp / "_bronze_manifest.json").write_text(bronze_manifest.model_dump_json(indent=2))

    log.info("built bronze: %d rows -> %s", table.num_rows, bronze_dir)
    return BronzeResult("built", bronze_dir, table.num_rows)
