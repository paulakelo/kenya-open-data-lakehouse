from pathlib import Path
from typing import Any

import pyarrow as pa
import yaml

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
