from datetime import date
from pathlib import Path

import pyarrow as pa
import pytest
from pydantic import ValidationError

from kenya_lakehouse.validation.contract import (
    RowCount,
    check_freshness,
    load_contract,
    validate_table,
)

from .helpers import good_row, make_contract, table_of


def test_real_contract_file_loads():
    assert load_contract("worldbank_population", Path("data_contracts")).version == 1


def test_valid_table_passes():
    assert validate_table(table_of([good_row()]), make_contract()) == []


def test_missing_column():
    table = table_of([good_row()]).drop_columns(["unit"])
    assert any("missing columns" in f for f in validate_table(table, make_contract()))


def test_wrong_type():
    table = table_of([good_row()])
    idx = table.column_names.index("year")
    table = table.set_column(idx, "year", pa.array(["2020"]))
    assert any("year: type" in f for f in validate_table(table, make_contract()))


def test_null_in_non_nullable():
    table = table_of([good_row(year=None)])
    assert any("non-nullable" in f for f in validate_table(table, make_contract()))


def test_duplicate_primary_key():
    table = table_of([good_row(), good_row()])
    assert any("duplicate" in f for f in validate_table(table, make_contract()))


def test_row_count_bounds():
    contract = make_contract(row_count={"min": 2, "max": 50})
    assert any("row count" in f for f in validate_table(table_of([good_row()]), contract))


def test_disallowed_value():
    table = table_of([good_row(country_iso3="UGA")])
    assert any("country_iso3" in f for f in validate_table(table, make_contract()))


def test_year_out_of_range():
    table = table_of([good_row(year=1800)])
    assert any("year: range" in f for f in validate_table(table, make_contract()))


def test_null_fraction():
    rows = [good_row(year=2000 + i, value=None) for i in range(3)]
    assert any("null fraction" in f for f in validate_table(table_of(rows), make_contract()))


def test_all_failures_reported_together():
    table = table_of([good_row(country_iso3="UGA"), good_row(country_iso3="UGA")])
    failures = validate_table(table, make_contract())
    assert len(failures) >= 2  # disallowed value AND duplicate key


def test_freshness():
    assert check_freshness(date(2026, 7, 1), date(2026, 10, 1), 730) == []
    assert check_freshness(date(2020, 1, 1), date(2026, 10, 1), 730) != []


def test_row_count_min_greater_than_max_rejected():
    with pytest.raises(ValidationError, match="row_count.min must be <= row_count.max"):
        RowCount(min=10, max=5)


def test_unique_key_violation():
    contract = make_contract(unique_keys=[["country_name"]])
    table = table_of([good_row(year=2019), good_row(year=2020)])  # same country_name, different PK
    assert any("duplicate" in f for f in validate_table(table, contract))


def test_sum_equals_passes():
    contract = make_contract(sum_equals=[{"parts": ["decimal", "decimal"], "total": "year"}])
    table = table_of([good_row(decimal=1010, year=2020)])
    assert validate_table(table, contract) == []


def test_sum_equals_fails_when_mismatched():
    contract = make_contract(sum_equals=[{"parts": ["decimal", "decimal"], "total": "year"}])
    table = table_of([good_row(decimal=1000, year=2020)])
    failures = validate_table(table, contract)
    assert any("sum_equals: decimal + decimal != year" in f for f in failures)
