from datetime import date
from pathlib import Path
from typing import Literal

import pyarrow as pa
import pyarrow.compute as pc
import yaml
from pydantic import BaseModel, ConfigDict, model_validator

ARROW_TYPES: dict[str, pa.DataType] = {
    "string": pa.string(),
    "int32": pa.int32(),
    "float64": pa.float64(),
}


class ColumnSpec(BaseModel):
    name: str
    type: Literal["string", "int32", "float64"]
    nullable: bool


class RowCount(BaseModel):
    min: int
    max: int

    @model_validator(mode="after")
    def _ordered(self) -> "RowCount":
        if self.min > self.max:
            raise ValueError("row_count.min must be <= row_count.max")
        return self


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset: str
    version: int
    columns: list[ColumnSpec]
    primary_key: list[str]
    row_count: RowCount
    max_null_fraction: dict[str, float] = {}
    allowed_values: dict[str, list[str]] = {}
    int_ranges: dict[str, tuple[int, int]] = {}
    max_source_age_days: int


class ContractViolation(Exception):
    def __init__(self, failures: list[str]) -> None:
        self.failures = failures
        super().__init__("data contract violated:\n  - " + "\n  - ".join(failures))


def load_contract(dataset: str, contract_dir: Path) -> Contract:
    path = contract_dir / f"{dataset}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"No data contract at {path}")
    return Contract.model_validate(yaml.safe_load(path.read_text()))


def arrow_schema(contract: Contract) -> pa.Schema:
    return pa.schema(
        [pa.field(c.name, ARROW_TYPES[c.type], nullable=c.nullable) for c in contract.columns]
    )


def validate_table(table: pa.Table, contract: Contract) -> list[str]:
    """Return ALL failures (empty list = pass). Lineage columns (prefix '_') are ignored."""
    failures: list[str] = []
    data_cols = [n for n in table.column_names if not n.startswith("_")]
    expected = [c.name for c in contract.columns]

    missing = sorted(set(expected) - set(data_cols))
    unexpected = sorted(set(data_cols) - set(expected))
    if missing:
        failures.append(f"missing columns: {missing}")
    if unexpected:
        failures.append(f"unexpected columns (schema drift): {unexpected}")
    if missing:
        return failures  # remaining checks need these columns

    for spec in contract.columns:
        col = table[spec.name]
        if col.type != ARROW_TYPES[spec.type]:
            failures.append(f"{spec.name}: type {col.type}, contract says {spec.type}")
        if col.null_count and not spec.nullable:
            failures.append(f"{spec.name}: {col.null_count} nulls in non-nullable column")

    for name, max_frac in contract.max_null_fraction.items():
        frac = table[name].null_count / max(table.num_rows, 1)
        if frac > max_frac:
            failures.append(f"{name}: null fraction {frac:.2%} exceeds {max_frac:.2%}")

    pk = contract.primary_key
    unique_rows = table.select(pk).group_by(pk).aggregate([]).num_rows
    if unique_rows != table.num_rows:
        failures.append(f"primary key {pk}: {table.num_rows - unique_rows} duplicate rows")

    lo, hi = contract.row_count.min, contract.row_count.max
    if not lo <= table.num_rows <= hi:
        failures.append(f"row count {table.num_rows} outside [{lo}, {hi}]")

    for name, allowed in contract.allowed_values.items():
        col = table[name]
        bad = pc.filter(col, pc.invert(pc.is_in(col, value_set=pa.array(allowed))))
        if len(bad):
            sample = bad.unique().to_pylist()[:5]
            failures.append(f"{name}: values outside {allowed}, e.g. {sample}")

    for name, (rng_lo, rng_hi) in contract.int_ranges.items():
        if not pa.types.is_integer(table[name].type):
            continue
        mm = pc.min_max(table[name]).as_py()
        if mm["min"] is not None and (mm["min"] < rng_lo or mm["max"] > rng_hi):
            msg = f"{name}: range [{mm['min']}, {mm['max']}] outside [{rng_lo}, {rng_hi}]"
            failures.append(msg)

    return failures


def check_freshness(source_last_updated: date, today: date, max_age_days: int) -> list[str]:
    age = (today - source_last_updated).days
    if age > max_age_days:
        return [f"source stale: last updated {source_last_updated} ({age} days > {max_age_days})"]
    return []
