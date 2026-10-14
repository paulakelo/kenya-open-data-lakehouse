import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, assert_never

import httpx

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
from kenya_lakehouse.storage import LakeStore, LocalStore

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunResult:
    status: Literal["ingested", "unchanged"]
    run_dir: Path
    fingerprint: str


def compute_fingerprint(files: list[FetchedFile]) -> str:
    lines = sorted(f"{f.filename}:{sha256_bytes(f.content)}" for f in files)
    return sha256_bytes("\n".join(lines).encode())


def latest_run(
    dataset_dir: Path | str,
    store: LakeStore | None = None,
) -> tuple[Path, Manifest] | None:
    if store is None:
        dataset_path = Path(dataset_dir)
        runs = sorted(dataset_path.glob("retrieved_at=*"))  # UTC timestamps sort lexically
        valid_runs = [r for r in runs if (r / "_manifest.json").exists()]
        if not valid_runs:
            return None
        manifest = Manifest.model_validate_json((valid_runs[-1] / "_manifest.json").read_text())
        return valid_runs[-1], manifest

    prefix = str(dataset_dir).strip("/")
    run_names = store.list_runs(prefix, manifest_filename="_manifest.json")
    if not run_names:
        return None
    latest_run_name = run_names[-1]
    manifest_bytes = store.read_bytes(f"{prefix}/{latest_run_name}/_manifest.json")
    manifest = Manifest.model_validate_json(manifest_bytes)
    run_path = (
        store.root / prefix / latest_run_name
        if isinstance(store, LocalStore)
        else Path(f"{prefix}/{latest_run_name}")
    )
    return run_path, manifest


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
    assert_never(cfg)


def run_ingestion(
    cfg: AnyDatasetConfig,
    lake_root: Path | str,
    *,
    client: httpx.Client | None = None,
    now: datetime | None = None,
    local_file: Path | None = None,
    store: LakeStore | None = None,
) -> RunResult:
    now = now or datetime.now(UTC)
    owns_client = client is None
    client = client or httpx.Client(
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "kenya-open-data-lakehouse/0.1"},
    )
    try:
        files = _fetch(client, cfg, local_file=local_file)
    finally:
        if owns_client:
            client.close()

    fingerprint = compute_fingerprint(files)
    if store is None:
        store = LocalStore(lake_root)

    dataset_rel_prefix = f"raw/{cfg.source}/{cfg.name}"
    latest = latest_run(dataset_rel_prefix, store=store)

    if latest and latest[1].content_fingerprint == fingerprint:
        log.info("no change since %s; nothing written", latest[0].name)
        if isinstance(store, LocalStore):
            _log_run(store.root / dataset_rel_prefix, now, "unchanged", fingerprint)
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
    run_rel_prefix = f"{dataset_rel_prefix}/retrieved_at={now:%Y%m%dT%H%M%SZ}"
    files_dict: dict[str, bytes] = {f.filename: f.content for f in files}
    files_dict["_manifest.json"] = manifest.model_dump_json(indent=2).encode("utf-8")

    out_str = store.write_run(run_rel_prefix, files_dict, manifest_filename="_manifest.json")
    out_path = Path(out_str)

    if isinstance(store, LocalStore):
        _log_run(store.root / dataset_rel_prefix, now, "ingested", fingerprint)

    log.info("ingested %d files into %s", len(files), out_str)
    return RunResult("ingested", out_path, fingerprint)
