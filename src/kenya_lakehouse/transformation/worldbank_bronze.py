import json
from datetime import date
from pathlib import Path
from typing import Any

import pyarrow as pa

from kenya_lakehouse.metadata.manifest import Manifest
from kenya_lakehouse.validation.contract import Contract, arrow_schema

EXPECTED_ROW_KEYS = {
    "indicator",
    "country",
    "countryiso3code",
    "date",
    "value",
    "unit",
    "obs_status",
    "decimal",
}

LINEAGE_FIELDS = [
    pa.field("_source", pa.string()),
    pa.field("_dataset", pa.string()),
    pa.field("_raw_run", pa.string()),
    pa.field("_raw_file", pa.string()),
    pa.field("_raw_row", pa.int32()),
    pa.field("_raw_sha256", pa.string()),
    pa.field("_retrieved_at", pa.timestamp("us", tz="UTC")),
    pa.field("_source_last_updated", pa.date32()),
    pa.field("_pipeline_version", pa.string()),
    pa.field("_git_sha", pa.string()),
]


class RawParseError(Exception):
    """Raw data does not look like what we expect (usually source schema drift)."""


def parse_file(content: bytes, filename: str) -> tuple[list[dict[str, Any]], date]:
    payload = json.loads(content)
    head, rows = payload[0], payload[1]
    try:
        last_updated = date.fromisoformat(head["lastupdated"])
    except (KeyError, ValueError) as exc:
        raise RawParseError(f"{filename}: missing or bad 'lastupdated'") from exc

    out: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        keys = set(row)
        if keys != EXPECTED_ROW_KEYS:
            raise RawParseError(
                f"{filename} row {i}: source schema drift, "
                f"missing={sorted(EXPECTED_ROW_KEYS - keys)} "
                f"unexpected={sorted(keys - EXPECTED_ROW_KEYS)}"
            )
        try:
            out.append(
                {
                    "indicator_id": row["indicator"]["id"],
                    "indicator_name": row["indicator"]["value"],
                    "country_id": row["country"]["id"],
                    "country_iso3": row["countryiso3code"],
                    "country_name": row["country"]["value"],
                    "year": int(row["date"]),
                    "value": None if row["value"] is None else float(row["value"]),
                    "unit": row["unit"],
                    "obs_status": row["obs_status"],
                    "decimal": None if row["decimal"] is None else int(row["decimal"]),
                    "_raw_row": i,
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise RawParseError(f"{filename} row {i}: {exc!r}") from exc
    return out, last_updated


def build_table(
    raw_dir: Path,
    manifest: Manifest,
    contract: Contract,
    *,
    pipeline_version: str,
    git_sha: str | None,
) -> tuple[pa.Table, date]:
    """Parse every file of a raw run into one table; return it with the newest source date."""
    raw_run = raw_dir.name.removeprefix("retrieved_at=")
    all_rows: list[dict[str, Any]] = []
    newest = date.min
    for rec in manifest.files:
        rows, last_updated = parse_file((raw_dir / rec.filename).read_bytes(), rec.filename)
        newest = max(newest, last_updated)
        for row in rows:
            row.update(
                _source=manifest.source,
                _dataset=manifest.dataset,
                _raw_run=raw_run,
                _raw_file=rec.filename,
                _raw_sha256=rec.sha256,
                _retrieved_at=manifest.retrieved_at,
                _source_last_updated=last_updated,
                _pipeline_version=pipeline_version,
                _git_sha=git_sha,
            )
        all_rows.extend(rows)

    # Relaxed nullability here on purpose: let validate_table report null problems
    # as contract failures instead of crashing during Arrow construction.
    data_fields = [f.with_nullable(True) for f in arrow_schema(contract)]
    schema = pa.schema([*data_fields, *LINEAGE_FIELDS])
    try:
        table = pa.Table.from_pylist(all_rows, schema=schema)
    except (pa.ArrowInvalid, pa.ArrowTypeError) as exc:
        raise RawParseError(f"cannot build table with contract schema: {exc}") from exc
    return table.sort_by([(c, "ascending") for c in contract.primary_key]), newest
