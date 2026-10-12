import json
from datetime import date
from pathlib import Path
from typing import Any

import pyarrow as pa
import shapely
import shapely.geometry
from shapely.errors import ShapelyError

from kenya_lakehouse.metadata.manifest import Manifest
from kenya_lakehouse.transformation.lineage import LINEAGE_FIELDS, lineage_values
from kenya_lakehouse.validation.contract import Contract, arrow_schema

EXPECTED_PROPERTY_KEYS = {"shapeGroup", "shapeID", "shapeISO", "shapeName", "shapeType"}


class GeoParseError(Exception):
    """Raw GeoJSON does not look like what we expect (usually source drift)."""


def _is_crs84(crs: dict[str, Any]) -> bool:
    name = str(crs.get("properties", {}).get("name", ""))
    return any(token in name for token in ("CRS84", "EPSG:4326", "EPSG::4326"))


def _geo_metadata(geoms: list[Any]) -> bytes:
    """GeoParquet 1.1 'geo' key. CRS is omitted on purpose: the spec defaults to OGC:CRS84."""
    minx, miny, maxx, maxy = (float(v) for v in shapely.total_bounds(geoms))
    meta = {
        "version": "1.1.0",
        "primary_column": "geometry",
        "columns": {
            "geometry": {
                "encoding": "WKB",
                "geometry_types": sorted({g.geom_type for g in geoms}),
                "bbox": [minx, miny, maxx, maxy],
            }
        },
    }
    return json.dumps(meta).encode()


def build_table(
    raw_dir: Path,
    manifest: Manifest,
    contract: Contract,
    *,
    pipeline_version: str,
    git_sha: str | None,
) -> tuple[pa.Table, date | None]:
    geo_files = [r for r in manifest.files if r.filename.endswith(".geojson")]
    if len(geo_files) != 1:
        raise GeoParseError(f"expected exactly one .geojson in raw run, found {len(geo_files)}")
    rec = geo_files[0]

    collection = json.loads((raw_dir / rec.filename).read_bytes())
    crs = collection.get("crs")
    if crs is not None and not _is_crs84(crs):
        raise GeoParseError(f"GeoJSON declares a non-WGS84 CRS: {crs}")

    rows: list[dict[str, Any]] = []
    geoms: list[Any] = []
    for i, feature in enumerate(collection["features"]):
        props = feature.get("properties") or {}
        keys = set(props)
        if keys != EXPECTED_PROPERTY_KEYS:
            raise GeoParseError(
                f"feature {i}: source schema drift, "
                f"missing={sorted(EXPECTED_PROPERTY_KEYS - keys)} "
                f"unexpected={sorted(keys - EXPECTED_PROPERTY_KEYS)}"
            )
        wkb = None
        if feature.get("geometry") is not None:
            try:
                geom = shapely.geometry.shape(feature["geometry"])
            except (ValueError, TypeError, KeyError, ShapelyError) as exc:
                raise GeoParseError(f"feature {i}: unreadable geometry: {exc!r}") from exc
            geoms.append(geom)
            wkb = shapely.to_wkb(geom)
        row: dict[str, Any] = {
            "shape_group": props["shapeGroup"],
            "shape_id": props["shapeID"],
            "shape_iso": props["shapeISO"],
            "shape_name": props["shapeName"],
            "shape_type": props["shapeType"],
            "geometry": wkb,
            "_raw_row": i,
        }
        row.update(
            lineage_values(
                raw_dir,
                manifest,
                rec,
                source_last_updated=None,
                pipeline_version=pipeline_version,
                git_sha=git_sha,
            )
        )
        rows.append(row)
    if not geoms:
        raise GeoParseError("no geometries found in GeoJSON")

    # Relaxed nullability so contract validation reports null problems itself.
    data_fields = [f.with_nullable(True) for f in arrow_schema(contract)]
    schema = pa.schema([*data_fields, *LINEAGE_FIELDS])
    try:
        table = pa.Table.from_pylist(rows, schema=schema)
    except (pa.ArrowInvalid, pa.ArrowTypeError) as exc:
        raise GeoParseError(f"cannot build table with contract schema: {exc}") from exc

    table = table.sort_by([(c, "ascending") for c in contract.primary_key])
    # Attach GeoParquet metadata after sorting; pq.write_table stores it in the file footer.
    return table.replace_schema_metadata({b"geo": _geo_metadata(geoms)}), None
