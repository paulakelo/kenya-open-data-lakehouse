import re
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import yaml


class CrosswalkError(Exception):
    """Raised when county crosswalk matching fails."""


@dataclass(frozen=True)
class CountyMatch:
    census_county_name: str
    canonical_name: str
    shape_iso: str
    shape_id: str
    population_total: int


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
) -> list[CountyMatch]:
    """Perform strict 1-to-1 matching between Census county names and GeoBoundaries shapes."""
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

    # 2. Match Census rows
    norm_aliases = {normalize_name(k): v for k, v in aliases.items()}
    matches: list[CountyMatch] = []
    matched_geo_keys: set[str] = set()
    unmatched_census: list[str] = []
    duplicate_matches: list[str] = []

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
            )
        )

    # 3. Detect leftovers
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

    if failures:
        msg = "Crosswalk 1-to-1 match failed:\n  - " + "\n  - ".join(failures)
        raise CrosswalkError(msg)

    return sorted(matches, key=lambda m: m.canonical_name)
