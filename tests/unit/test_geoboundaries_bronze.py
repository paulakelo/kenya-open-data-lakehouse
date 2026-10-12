import json
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import respx
import shapely
import shapely.geometry

from kenya_lakehouse.ingestion.config import GeoBoundariesConfig
from kenya_lakehouse.ingestion.runner import latest_run
from kenya_lakehouse.transformation.bronze_runner import build_bronze
from kenya_lakehouse.transformation.geoboundaries_bronze import GeoParseError, build_table
from kenya_lakehouse.validation.contract import ContractViolation

from .helpers import geo_feature, ingest_geo, make_geo_contract, square


def _table(
    geo_cfg: GeoBoundariesConfig,
    tmp_path: Path,
    features: list[dict[str, Any]],
    **kw: Any,
) -> tuple[pa.Table, Any]:
    ingest_geo(geo_cfg, tmp_path, features, **kw)
    raw = latest_run(tmp_path / "raw" / geo_cfg.source / geo_cfg.name)
    assert raw is not None
    raw_dir, manifest = raw
    return build_table(raw_dir, manifest, make_geo_contract(), pipeline_version="t", git_sha=None)


@respx.mock
def test_table_has_wkb_lineage_and_geo_metadata(
    geo_cfg: GeoBoundariesConfig, tmp_path: Path
) -> None:
    table, source_date = _table(geo_cfg, tmp_path, [geo_feature(i) for i in range(3)])
    assert source_date is None and table.num_rows == 3
    row = table.to_pylist()[0]
    assert row["shape_name"] == "County0" and row["_raw_row"] == 0
    assert shapely.from_wkb(row["geometry"]).equals(shapely.geometry.shape(square(36, 0.5)))
    geo = json.loads(table.schema.metadata[b"geo"])
    assert geo["columns"]["geometry"]["geometry_types"] == ["Polygon"]


@respx.mock
def test_property_drift_raises(geo_cfg: GeoBoundariesConfig, tmp_path: Path) -> None:
    with pytest.raises(GeoParseError, match="schema drift"):
        _table(geo_cfg, tmp_path, [geo_feature(0, shapeExtra="x")])


@respx.mock
def test_non_wgs84_crs_member_rejected(geo_cfg: GeoBoundariesConfig, tmp_path: Path) -> None:
    crs = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::21097"}}
    with pytest.raises(GeoParseError, match="non-WGS84"):
        _table(geo_cfg, tmp_path, [geo_feature(0)], extra={"crs": crs})


@respx.mock
def test_end_to_end_writes_geoparquet(geo_cfg: GeoBoundariesConfig, tmp_path: Path) -> None:
    ingest_geo(geo_cfg, tmp_path, [geo_feature(i) for i in range(3)])
    result = build_bronze(geo_cfg, make_geo_contract(), tmp_path)
    assert result.status == "built" and result.rows == 3
    path = result.bronze_dir / "part-0.parquet"
    assert b"geo" in pq.read_schema(path).metadata  # survives the Parquet round trip


@respx.mock
def test_invalid_geometry_blocks_bronze(geo_cfg: GeoBoundariesConfig, tmp_path: Path) -> None:
    bowtie = {
        "type": "Polygon",
        "coordinates": [[[36, 0], [37, 1], [37, 0], [36, 1], [36, 0]]],
    }
    ingest_geo(geo_cfg, tmp_path, [geo_feature(0), geo_feature(1, geometry=bowtie)])
    with pytest.raises(ContractViolation, match="invalid geometries"):
        build_bronze(geo_cfg, make_geo_contract(), tmp_path)
    assert not (tmp_path / "bronze").exists()


@respx.mock
def test_duplicate_county_name_blocks_bronze(geo_cfg: GeoBoundariesConfig, tmp_path: Path) -> None:
    ingest_geo(geo_cfg, tmp_path, [geo_feature(0), geo_feature(1, shapeName="County0")])
    with pytest.raises(ContractViolation, match="duplicate"):
        build_bronze(geo_cfg, make_geo_contract(), tmp_path)
