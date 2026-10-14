import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, assert_never

import httpx

from kenya_lakehouse.common.fs import staged_dir
from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion import geoboundaries, manual, worldbank
from kenya_lakehouse.ingestion.config import (
    AnyDatasetConfig,
    GeoBoundariesConfig,
    ManualFileConfig,
    WorldBankConfig,
)
from kenya_lakehouse.ingestion.http import FetchedFile
from kenya_lakehouse.metadata.manifest import (
    FileRecord,
    Manifest,
    current_git_sha,
    pipeline_version,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunResult:
    status: Literal["ingested", "unchanged"]
    run_dir: Path
    fingerprint: str


def compute_fingerprint(files: list[FetchedFile]) -> str:
    lines = sorted(f"{f.filename}:{sha256_bytes(f.content)}" for f in files)
    return sha256_bytes("\n".join(lines).encode())


def latest_run(dataset_dir: Path) -> tuple[Path, Manifest] | None:
    runs = sorted(dataset_dir.glob("retrieved_at=*"))  # UTC timestamps sort lexically
    if not runs:
        return None
    manifest = Manifest.model_validate_json((runs[-1] / "_manifest.json").read_text())
    return runs[-1], manifest


def _log_run(dataset_dir: Path, now: datetime, status: str, fingerprint: str) -> None:
    dataset_dir.mkdir(parents=True, exist_ok=True)
    entry = {"at": now.isoformat(), "status": status, "fingerprint": fingerprint}
    with (dataset_dir / "_runs.jsonl").open("a") as fh:
        fh.write(json.dumps(entry) + "\n")


def _fetch(
    client: httpx.Client,
    cfg: AnyDatasetConfig,
    local_file: Path | None = None,
) -> list[FetchedFile]:
    if isinstance(cfg, WorldBankConfig):
        return worldbank.fetch_all(client, cfg)
    if isinstance(cfg, GeoBoundariesConfig):
        return geoboundaries.fetch_all(client, cfg)
    if isinstance(cfg, ManualFileConfig):
        return manual.load_manual_file(cfg, local_file)
    assert_never(cfg)  # adding another kind without handling it is a mypy error


def run_ingestion(
    cfg: AnyDatasetConfig,
    lake_root: Path,
    *,
    client: httpx.Client | None = None,
    now: datetime | None = None,
    local_file: Path | None = None,
) -> RunResult:
    now = now or datetime.now(UTC)
    owns_client = client is None
    client = client or httpx.Client(
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "kenya-open-data-lakehouse/0.1"},
    )
    try:
        # Fetch EVERYTHING in memory first: a failure leaves the lake untouched.
        files = _fetch(client, cfg, local_file=local_file)
    finally:
        if owns_client:
            client.close()

    fingerprint = compute_fingerprint(files)
    dataset_dir = lake_root / "raw" / cfg.source / cfg.name

    latest = latest_run(dataset_dir)
    if latest and latest[1].content_fingerprint == fingerprint:
        log.info("no change since %s; nothing written", latest[0].name)
        _log_run(dataset_dir, now, "unchanged", fingerprint)
        return RunResult("unchanged", latest[0], fingerprint)

    manifest = Manifest(
        dataset=cfg.name,
        source=cfg.source,
        retrieved_at=now,
        pipeline_version=pipeline_version(),
        git_sha=current_git_sha(),
        license=cfg.license,
        attribution=cfg.attribution,
        acquisition="manual" if isinstance(cfg, ManualFileConfig) else "http",
        content_fingerprint=fingerprint,
        files=[
            FileRecord(
                filename=f.filename,
                url=f.url,
                params=f.params,
                status_code=f.status_code,
                bytes=len(f.content),
                sha256=sha256_bytes(f.content),
            )
            for f in files
        ],
    )
    run_dir = dataset_dir / f"retrieved_at={now:%Y%m%dT%H%M%SZ}"
    with staged_dir(run_dir) as tmp:
        for f in files:
            (tmp / f.filename).write_bytes(f.content)
        (tmp / "_manifest.json").write_text(manifest.model_dump_json(indent=2))

    _log_run(dataset_dir, now, "ingested", fingerprint)
    log.info("ingested %d files into %s", len(files), run_dir)
    return RunResult("ingested", run_dir, fingerprint)
