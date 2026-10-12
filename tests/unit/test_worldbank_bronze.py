import json

import pytest

from kenya_lakehouse.transformation.worldbank_bronze import RawParseError, parse_file

from .helpers import wb_page, wb_row


def _bytes(payload) -> bytes:
    return json.dumps(payload).encode()


def test_flattens_row_and_keeps_null_value():
    rows, last = parse_file(_bytes(wb_page([wb_row(value=None)])), "f.json")
    assert rows[0]["indicator_id"] == "SP.POP.TOTL"
    assert rows[0]["year"] == 2020 and rows[0]["value"] is None and rows[0]["_raw_row"] == 0
    assert str(last) == "2026-07-01"


def test_unexpected_source_field_is_drift():
    row = wb_row()
    row["new_field"] = 1
    with pytest.raises(RawParseError, match="schema drift"):
        parse_file(_bytes(wb_page([row])), "f.json")


def test_missing_source_field_is_drift():
    row = wb_row()
    del row["unit"]
    with pytest.raises(RawParseError, match="schema drift"):
        parse_file(_bytes(wb_page([row])), "f.json")


def test_non_numeric_year_fails_loudly():
    row = wb_row()
    row["date"] = "20xx"
    with pytest.raises(RawParseError, match="row 0"):
        parse_file(_bytes(wb_page([row])), "f.json")
