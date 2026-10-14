import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pyarrow as pa
import respx
import yaml

from kenya_lakehouse.ingestion.config import GeoBoundariesConfig
from kenya_lakehouse.ingestion.runner import RunResult, run_ingestion
from kenya_lakehouse.validation.contract import Contract, arrow_schema


def wb_row(
    indicator: str = "SP.POP.TOTL", year: int = 2020, value: float | None = 1.0
) -> dict[str, Any]:
    return {
        "indicator": {"id": indicator, "value": "Population, total"},
        "country": {"id": "KE", "value": "Kenya"},
        "countryiso3code": "KEN",
        "date": str(year),
        "value": value,
        "unit": "",
        "obs_status": "",
        "decimal": 0,
    }


def wb_page(rows: list[dict[str, Any]], lastupdated: str = "2026-07-01") -> list[Any]:
    head = {
        "page": 1,
        "pages": 1,
        "per_page": 100,
        "total": len(rows),
        "lastupdated": lastupdated,
    }
    return [head, rows]


def make_contract(**overrides: Any) -> Contract:
    """The real contract, with the row-count floor lowered so tiny test data can pass."""
    raw = yaml.safe_load(Path("data_contracts/worldbank_population.yaml").read_text())
    raw["row_count"] = {"min": 1, "max": 50}
    raw.update(overrides)
    return Contract.model_validate(raw)


def good_row(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "indicator_id": "SP.POP.TOTL",
        "indicator_name": "Population, total",
        "country_id": "KE",
        "country_iso3": "KEN",
        "country_name": "Kenya",
        "year": 2020,
        "value": 1.0,
        "unit": "",
        "obs_status": "",
        "decimal": 0,
    }
    row.update(overrides)
    return row


def table_of(rows: list[dict[str, Any]]) -> pa.Table:
    schema = pa.schema([f.with_nullable(True) for f in arrow_schema(make_contract())])
    return pa.Table.from_pylist(rows, schema=schema)


GEO_API = "https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM1/"
GEO_GJ = (
    "https://github.com/wmgeolab/geoBoundaries/raw/abc123/releaseData/gbOpen/KEN/ADM1/g.geojson"
)


def square(x0: float, y0: float, size: float = 1.0) -> dict[str, Any]:
    ring = [[x0, y0], [x0 + size, y0], [x0 + size, y0 + size], [x0, y0 + size], [x0, y0]]
    return {"type": "Polygon", "coordinates": [ring]}


def geo_feature(
    i: int,
    geometry: dict[str, Any] | None = None,
    *,
    null_geometry: bool = False,
    **props: Any,
) -> dict[str, Any]:
    base = {
        "shapeGroup": "KEN",
        "shapeID": f"ID{i}",
        "shapeISO": f"KE-{i:02d}",
        "shapeName": f"County{i}",
        "shapeType": "ADM1",
    }
    base.update(props)
    geom = None if null_geometry else (geometry or square(36 + i * 1.5, 0.5))
    return {"type": "Feature", "properties": base, "geometry": geom}


def make_geo_contract(**overrides: Any) -> Contract:
    raw = yaml.safe_load(Path("data_contracts/geoboundaries_kenya_adm1.yaml").read_text())
    raw["row_count"] = {"min": 1, "max": 50}
    raw.update(overrides)
    return Contract.model_validate(raw)


def ingest_geo(
    cfg: GeoBoundariesConfig,
    lake: Path,
    features: list[dict[str, Any]],
    *,
    extra: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> RunResult:
    """Call inside a @respx.mock test."""
    body = json.dumps({"type": "FeatureCollection", "features": features, **(extra or {})}).encode()
    meta = {
        "boundaryID": "KEN-ADM1-1",
        "boundaryISO": "KEN",
        "boundaryType": "ADM1",
        "gjDownloadURL": GEO_GJ,
    }
    respx.get(GEO_API).mock(return_value=httpx.Response(200, json=meta))
    respx.get(GEO_GJ).mock(return_value=httpx.Response(200, content=body))
    return run_ingestion(cfg, lake, now=now or datetime(2026, 10, 14, 9, tzinfo=UTC))
