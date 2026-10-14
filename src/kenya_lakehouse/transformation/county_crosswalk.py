import json
import os
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.metadata.manifest import current_git_sha, pipeline_version


class CrosswalkError(Exception):
    """Raised when county crosswalk matching fails."""


@dataclass(frozen=True)
class CountyMatch:
    census_county_name: str
    canonical_name: str
    shape_iso: str
    shape_id: str
    population_total: int
    gcp_county_name: str | None = None


def normalize_name(name: str) -> str:
    """Casefold and strip non-alphanumerics for strict normalization."""
    return re.sub(r"[^a-z0-9]", "", name.casefold())


def load_aliases(alias_path: Path) -> dict[str, str]:
    if not alias_path.is_file():
        raise FileNotFoundError(f"Alias file not found at {alias_path}")
    data = yaml.safe_load(alias_path.read_text())
    if not isinstance(data, dict) or "aliases" not in data:
        raise ValueError(f"Invalid alias configuration in {alias_path}: missing 'aliases' key")
    aliases: dict[str, str] = data["aliases"]
    return aliases


def latest_bronze_run_id(lake_root: Path, source: str, dataset: str) -> str:
    dataset_dir = lake_root / "bronze" / source / dataset
    runs = sorted(dataset_dir.glob("raw_run=*"))
    if not runs:
        raise FileNotFoundError(f"No bronze runs found for {dataset} at {dataset_dir}")
    return runs[-1].name.split("=")[-1]


def latest_bronze_table(lake_root: Path, source: str, dataset: str) -> pa.Table:
    dataset_dir = lake_root / "bronze" / source / dataset
    runs = sorted(dataset_dir.glob("raw_run=*"))
    if not runs:
        raise FileNotFoundError(f"No bronze runs found for {dataset} at {dataset_dir}")
    latest_run_dir = runs[-1]
    parquet_file = latest_run_dir / "part-0.parquet"
    if not parquet_file.is_file():
        raise FileNotFoundError(f"Missing bronze Parquet at {parquet_file}")
    return pq.read_table(parquet_file)


def match_counties(
    census_table: pa.Table,
    geo_table: pa.Table,
    aliases: dict[str, str],
    gcp_table: pa.Table | None = None,
) -> list[CountyMatch]:
    """Perform strict 1-to-1 matching between Census/GCP county names and GeoBoundaries shapes."""
    for col in ["county_name", "total"]:
        if col not in census_table.column_names:
            raise CrosswalkError(f"Census table missing required column: {col!r}")

    for col in ["shape_name", "shape_iso", "shape_id"]:
        if col not in geo_table.column_names:
            raise CrosswalkError(f"GeoBoundaries table missing required column: {col!r}")

    # 1. Index GeoBoundaries targets by normalized name
    geo_by_norm: dict[str, tuple[str, str, str]] = {}
    for r in geo_table.to_pylist():
        s_name = str(r["shape_name"])
        s_iso = str(r["shape_iso"])
        s_id = str(r["shape_id"])
        norm_geo = normalize_name(s_name)
        if norm_geo in geo_by_norm:
            raise CrosswalkError(f"Duplicate normalized shape_name in GeoBoundaries: {s_name!r}")
        geo_by_norm[norm_geo] = (s_name, s_iso, s_id)

    norm_aliases = {normalize_name(k): v for k, v in aliases.items()}

    # 2. Match Census rows
    matches: list[CountyMatch] = []
    matched_geo_keys: set[str] = set()
    unmatched_census: list[str] = []
    duplicate_matches: list[str] = []

    # Optional 3. Match GCP rows
    gcp_by_target: dict[str, str] = {}
    unmatched_gcp: list[str] = []
    duplicate_gcp: list[str] = []

    if gcp_table is not None:
        if "county_name" not in gcp_table.column_names:
            raise CrosswalkError("GCP table missing required column: 'county_name'")
        for r in gcp_table.to_pylist():
            gcp_raw = str(r["county_name"])
            target_name = norm_aliases.get(normalize_name(gcp_raw), gcp_raw)
            norm_target = normalize_name(target_name)
            if norm_target not in geo_by_norm:
                unmatched_gcp.append(gcp_raw)
                continue
            if norm_target in gcp_by_target:
                duplicate_gcp.append(gcp_raw)
                continue
            gcp_by_target[norm_target] = gcp_raw

    for r in census_table.to_pylist():
        raw_name = str(r["county_name"])
        pop_total = int(r["total"])
        target_name = norm_aliases.get(normalize_name(raw_name), raw_name)
        norm_target = normalize_name(target_name)

        if norm_target not in geo_by_norm:
            unmatched_census.append(raw_name)
            continue

        if norm_target in matched_geo_keys:
            duplicate_matches.append(raw_name)
            continue

        matched_geo_keys.add(norm_target)
        can_name, iso, sid = geo_by_norm[norm_target]
        matches.append(
            CountyMatch(
                census_county_name=raw_name,
                canonical_name=can_name,
                shape_iso=iso,
                shape_id=sid,
                population_total=pop_total,
                gcp_county_name=gcp_by_target.get(norm_target),
            )
        )

    # 4. Detect leftovers
    unmatched_geo = [geo_by_norm[k][0] for k in sorted(geo_by_norm) if k not in matched_geo_keys]

    failures: list[str] = []
    if unmatched_census:
        failures.append(
            f"{len(unmatched_census)} unmatched Census counties: {sorted(unmatched_census)}"
        )
    if unmatched_geo:
        failures.append(
            f"{len(unmatched_geo)} unmatched GeoBoundaries counties: {sorted(unmatched_geo)}"
        )
    if duplicate_matches:
        dupe_list = sorted(duplicate_matches)
        failures.append(f"{len(duplicate_matches)} duplicate matched Census counties: {dupe_list}")
    if unmatched_gcp:
        failures.append(f"{len(unmatched_gcp)} unmatched GCP counties: {sorted(unmatched_gcp)}")
    if duplicate_gcp:
        dupe_gcp_list = sorted(duplicate_gcp)
        failures.append(f"{len(duplicate_gcp)} duplicate matched GCP counties: {dupe_gcp_list}")

    if failures:
        msg = "Crosswalk 1-to-1 match failed:\n  - " + "\n  - ".join(failures)
        raise CrosswalkError(msg)

    return sorted(matches, key=lambda m: m.canonical_name)


def build_crosswalk_table(matches: list[CountyMatch]) -> pa.Table:
    """Build standardized Arrow table from verified CountyMatch objects."""
    return pa.table(
        {
            "county_iso": pa.array([m.shape_iso for m in matches], pa.string()),
            "canonical_name": pa.array([m.canonical_name for m in matches], pa.string()),
            "shape_id": pa.array([m.shape_id for m in matches], pa.string()),
            "census_county_name": pa.array([m.census_county_name for m in matches], pa.string()),
            "gcp_county_name": pa.array(
                [m.gcp_county_name or m.census_county_name.upper() for m in matches], pa.string()
            ),
        }
    )


def write_crosswalk_parquet(lake_root: Path, alias_path: Path) -> Path:
    """Atomically write silver/crosswalk/county_crosswalk.parquet and manifest."""
    aliases = load_aliases(alias_path)
    census_table = latest_bronze_table(lake_root, "knbs", "knbs_census2019_vol1")
    geo_table = latest_bronze_table(lake_root, "geoboundaries", "geoboundaries_kenya_adm1")
    gcp_table = latest_bronze_table(lake_root, "knbs", "knbs_gcp2025")

    census_run = latest_bronze_run_id(lake_root, "knbs", "knbs_census2019_vol1")
    geo_run = latest_bronze_run_id(lake_root, "geoboundaries", "geoboundaries_kenya_adm1")
    gcp_run = latest_bronze_run_id(lake_root, "knbs", "knbs_gcp2025")

    matches = match_counties(census_table, geo_table, aliases, gcp_table=gcp_table)
    table = build_crosswalk_table(matches)

    out_dir = lake_root / "silver" / "crosswalk"
    out_dir.mkdir(parents=True, exist_ok=True)
    parquet_path = out_dir / "county_crosswalk.parquet"
    manifest_path = out_dir / "_crosswalk_manifest.json"

    tmp_parquet = out_dir / f".county_crosswalk-{uuid.uuid4().hex}.parquet"
    tmp_manifest = out_dir / f".manifest-{uuid.uuid4().hex}.json"

    try:
        pq.write_table(table, tmp_parquet, compression="zstd")
        sha256 = sha256_bytes(tmp_parquet.read_bytes())
        now = datetime.now(UTC)
        manifest_data = {
            "artifact": "county_crosswalk",
            "row_count": table.num_rows,
            "columns": {f.name: str(f.type) for f in table.schema},
            "parquet_sha256": sha256,
            "pipeline_version": pipeline_version(),
            "git_sha": current_git_sha(),
            "built_at": now.isoformat(),
            "sources": {
                "geoboundaries": {"dataset": "geoboundaries_kenya_adm1", "raw_run": geo_run},
                "census": {"dataset": "knbs_census2019_vol1", "raw_run": census_run},
                "gcp": {"dataset": "knbs_gcp2025", "raw_run": gcp_run},
            },
        }
        tmp_manifest.write_text(json.dumps(manifest_data, indent=2))

        # Atomic flush & publish
        with tmp_parquet.open("rb") as fh:
            os.fsync(fh.fileno())
        with tmp_manifest.open("rb") as fh:
            os.fsync(fh.fileno())

        os.replace(tmp_parquet, parquet_path)
        os.replace(tmp_manifest, manifest_path)
    except BaseException:
        tmp_parquet.unlink(missing_ok=True)
        tmp_manifest.unlink(missing_ok=True)
        raise

    return parquet_path
