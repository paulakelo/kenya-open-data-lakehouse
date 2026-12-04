import logging
import tempfile
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal, Protocol, assert_never

import pyarrow as pa
import pyarrow.parquet as pq

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.config import (
    AnyDatasetConfig,
    GeoBoundariesConfig,
    ManualFileConfig,
    WorldBankConfig,
)
from kenya_lakehouse.ingestion.runner import latest_run
from kenya_lakehouse.metadata.manifest import (
    BronzeManifest,
    Manifest,
    current_git_sha,
    pipeline_version,
)
from kenya_lakehouse.storage import LakeStore, LocalStore
from kenya_lakehouse.transformation import (
    census_bronze,
    gcp_bronze,
    gcp_population_bronze,
    geoboundaries_bronze,
    worldbank_bronze,
)
from kenya_lakehouse.validation.contract import (
    Contract,
    ContractViolation,
    check_freshness,
    validate_table,
)
from kenya_lakehouse.validation.spatial import validate_spatial

log = logging.getLogger(__name__)


class RawIntegrityError(Exception):
    """A raw file no longer matches the hash recorded at ingestion."""


@dataclass(frozen=True)
class BronzeResult:
    status: Literal["built", "exists"]
    bronze_dir: Path
    rows: int


class Builder(Protocol):
    def __call__(
        self,
        raw_dir: Path,
        manifest: Manifest,
        contract: Contract,
        *,
        pipeline_version: str,
        git_sha: str | None,
    ) -> (
        tuple[pa.Table, date | None]
        | tuple[pa.Table, date | None, list[str], int | None]
        | tuple[pa.Table, date | None, list[str], int | None, dict[str, Any]]
    ): ...


def _builder_for(cfg: AnyDatasetConfig) -> Builder:
    if isinstance(cfg, WorldBankConfig):
        return worldbank_bronze.build_table
    if isinstance(cfg, GeoBoundariesConfig):
        return geoboundaries_bronze.build_table
    if isinstance(cfg, ManualFileConfig):
        builders: dict[str, Builder] = {
            "knbs_census2019_vol1": census_bronze.build_table,
            "knbs_gcp2025": gcp_bronze.build_table,
            "knbs_gcp2025_constant": gcp_bronze.build_constant_table,
            "knbs_gcp2025_population": gcp_population_bronze.build_table,
        }
        if cfg.name in builders:
            return builders[cfg.name]
        raise NotImplementedError(f"No bronze builder implemented for manual dataset {cfg.name!r}")
    assert_never(cfg)


def _verify_raw_integrity(raw_prefix: str, manifest: Manifest, store: LakeStore) -> None:
    for rec in manifest.files:
        actual = sha256_bytes(store.read_bytes(f"{raw_prefix}/{rec.filename}"))
        if actual != rec.sha256:
            msg = f"{rec.filename}: hash {actual[:12]} != manifest {rec.sha256[:12]}"
            raise RawIntegrityError(msg)


def build_bronze(
    cfg: AnyDatasetConfig,
    contract: Contract,
    lake_root: Path | str,
    *,
    now: datetime | None = None,
    store: LakeStore | None = None,
) -> BronzeResult:
    now = now or datetime.now(UTC)
    if store is None:
        store = LocalStore(lake_root)

    raw_name = (
        cfg.raw_dataset if isinstance(cfg, ManualFileConfig) and cfg.raw_dataset else cfg.name
    )
    raw_prefix = f"raw/{cfg.source}/{raw_name}"
    latest = latest_run(raw_prefix, store=store)
    if latest is None:
        raise FileNotFoundError(f"No raw runs for {cfg.name}; run `lakehouse ingest` first")
    raw_rel_path, manifest = latest

    raw_run = raw_rel_path.name.removeprefix("retrieved_at=")
    bronze_prefix = f"bronze/{cfg.source}/{cfg.name}/raw_run={raw_run}"
    manifest_rel_path = f"{bronze_prefix}/_bronze_manifest.json"

    if store.exists(manifest_rel_path):
        existing = BronzeManifest.model_validate_json(store.read_bytes(manifest_rel_path))
        log.info("bronze for raw run %s already exists; skipping", raw_run)
        existing_dir = (
            store.root / bronze_prefix if isinstance(store, LocalStore) else Path(bronze_prefix)
        )
        return BronzeResult("exists", existing_dir, existing.row_count)

    _verify_raw_integrity(str(raw_rel_path), manifest, store)

    version, sha = pipeline_version(), current_git_sha()

    # If LocalStore, pass local raw_dir Path directly. Otherwise, download files to temp dir.
    if isinstance(store, LocalStore):
        builder_raw_dir = store.root / raw_rel_path
        builder_res = _builder_for(cfg)(
            builder_raw_dir, manifest, contract, pipeline_version=version, git_sha=sha
        )
    else:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            for rec in manifest.files:
                (tmp_path / rec.filename).write_bytes(
                    store.read_bytes(f"{raw_rel_path}/{rec.filename}")
                )
            builder_res = _builder_for(cfg)(
                tmp_path, manifest, contract, pipeline_version=version, git_sha=sha
            )

    extra_failures: list[str] = []
    national_total: int | None = None
    edition: str | None = None
    units: str | None = None
    price_basis: str | None = None
    national_totals: dict[str, int] | None = None

    if len(builder_res) == 4:
        table, source_last_updated, extra_failures, national_total = builder_res
    elif len(builder_res) == 5:
        table, source_last_updated, extra_failures, national_total, extra_meta = builder_res
        edition = extra_meta.get("edition")
        units = extra_meta.get("units")
        price_basis = extra_meta.get("price_basis")
        national_totals = extra_meta.get("national_totals")
    else:
        table, source_last_updated = builder_res

    failures = validate_table(table, contract)
    failures += extra_failures
    if contract.spatial:
        failures += validate_spatial(table, contract.spatial)
    if contract.max_source_age_days is not None:
        if source_last_updated is None:
            failures.append("contract requires source freshness but the source date is unknown")
        else:
            failures += check_freshness(
                source_last_updated, now.date(), contract.max_source_age_days
            )
    if failures:
        raise ContractViolation(failures)  # nothing has been written yet

    buf = pa.BufferOutputStream()
    pq.write_table(table, buf, compression="zstd")
    parquet_bytes = buf.getvalue().to_pybytes()
    parquet_sha = sha256_bytes(parquet_bytes)

    bronze_manifest = BronzeManifest(
        dataset=cfg.name,
        raw_run=raw_run,
        contract_version=contract.version,
        row_count=table.num_rows,
        columns={f.name: str(f.type) for f in table.schema},
        parquet_sha256=parquet_sha,
        pipeline_version=version,
        git_sha=sha,
        built_at=now,
        national_total=national_total,
        edition=edition,
        units=units,
        price_basis=price_basis,
        national_totals=national_totals,
    )

    files_dict = {
        "part-0.parquet": parquet_bytes,
        "_bronze_manifest.json": bronze_manifest.model_dump_json(indent=2).encode("utf-8"),
    }
    out_uri = store.write_run(bronze_prefix, files_dict, manifest_filename="_bronze_manifest.json")

    log.info("built bronze: %d rows -> %s", table.num_rows, out_uri)
    return BronzeResult("built", Path(out_uri), table.num_rows)
