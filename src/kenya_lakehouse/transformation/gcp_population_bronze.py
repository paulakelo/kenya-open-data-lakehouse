import io
import re
from datetime import date
from pathlib import Path
from typing import Any

import pdfplumber
import pyarrow as pa

from kenya_lakehouse.metadata.manifest import Manifest
from kenya_lakehouse.transformation.gcp_bronze import GcpParseError, ROUNDING_TOLERANCE
from kenya_lakehouse.transformation.lineage import LINEAGE_FIELDS, lineage_values
from kenya_lakehouse.validation.contract import Contract, arrow_schema

POP_TABLE_TITLE_REGEX = re.compile(
    r"Table\s+1\s*:\s*Population\s+from\s+2019\s+Census\s+and\s+Projected\s+Population",
    re.IGNORECASE,
)
POP_HEADER_MARKER_REGEX = re.compile(r"2019\s+KPHC|Land\s+Area", re.IGNORECASE)
POP_ROW_PATTERN = re.compile(
    r"^(.+?)\s+([\d,]+)\s+([\d,.]+)\s+([\d,]+)\s+"
    r"([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$"
)
POP_YEARS = [2019, 2020, 2021, 2022, 2023, 2024]


def _parse_int_val(raw: str) -> int:
    return int(raw.replace(",", "").strip())


def _parse_float_val(raw: str) -> float:
    return float(raw.replace(",", "").strip())


def parse_gcp_population_pdf(
    pdf_bytes: bytes,
    filename: str,
) -> tuple[list[dict[str, Any]], dict[str, int] | None]:
    """Parse Table 1 (2019 actual + 2020-2024 projected county population) from GCP 2025 PDF."""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        target_pno: int | None = None
        for idx, page in enumerate(pdf.pages, 1):
            txt = page.extract_text() or ""
            if POP_TABLE_TITLE_REGEX.search(txt) and POP_HEADER_MARKER_REGEX.search(txt):
                target_pno = idx
                break

        if target_pno is None:
            raise GcpParseError(f"{filename}: could not locate Table 1 in document")

        page = pdf.pages[target_pno - 1]
        lines = (page.extract_text() or "").splitlines()
        county_rows: list[dict[str, Any]] = []
        kenya_totals: dict[str, int] | None = None
        table_started = False

        for line in lines:
            stripped = line.strip()
            if not table_started:
                if POP_TABLE_TITLE_REGEX.search(stripped):
                    table_started = True
                continue
            if not stripped:
                continue

            m = POP_ROW_PATTERN.match(stripped)
            if not m:
                continue

            raw_name = m.group(1).strip()
            pop_2019 = _parse_int_val(m.group(2))
            land_area = _parse_float_val(m.group(3))
            density_2019 = _parse_int_val(m.group(4))
            proj = [_parse_int_val(m.group(i)) for i in range(5, 10)]

            pop_vals = {
                "pop_2019": pop_2019,
                "pop_2020": proj[0],
                "pop_2021": proj[1],
                "pop_2022": proj[2],
                "pop_2023": proj[3],
                "pop_2024": proj[4],
            }

            if raw_name.upper() == "KENYA":
                kenya_totals = pop_vals
            else:
                county_rows.append(
                    {
                        "county_name": raw_name,
                        "land_area_sq_km": land_area,
                        "density_2019": density_2019,
                        **pop_vals,
                        "_raw_page": target_pno,
                        "_raw_row": len(county_rows),
                    }
                )

    return county_rows, kenya_totals


def build_table(
    raw_dir: Path,
    manifest: Manifest,
    contract: Contract,
    *,
    pipeline_version: str,
    git_sha: str | None,
) -> tuple[pa.Table, date | None, list[str], int | None, dict[str, Any]]:
    """Build Bronze table for GCP Table 1 (actual 2019 + projected 2020-2024 population)."""
    if not manifest.files:
        raise GcpParseError(f"manifest for {manifest.dataset} contains no files")

    file_rec = manifest.files[0]
    pdf_path = raw_dir / file_rec.filename
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Source PDF missing at {pdf_path}")

    pdf_bytes = pdf_path.read_bytes()
    county_rows, kenya_totals = parse_gcp_population_pdf(pdf_bytes, file_rec.filename)

    extra_failures: list[str] = []
    if kenya_totals is None:
        extra_failures.append("missing printed KENYA national total row in GCP Table 1")
    else:
        for yr in POP_YEARS:
            col = f"pop_{yr}"
            county_sum = sum(int(r[col]) for r in county_rows)
            printed_total = kenya_totals[col]
            diff = county_sum - printed_total
            if abs(diff) > ROUNDING_TOLERANCE:
                extra_failures.append(
                    f"GCP Table 1 {yr} population reconciliation mismatch: "
                    f"county sum {county_sum} != printed KENYA {printed_total} "
                    f"(diff {diff} exceeds tolerance {ROUNDING_TOLERANCE})"
                )

    for row in county_rows:
        raw_page = row.pop("_raw_page")
        row.update(
            lineage_values(
                raw_dir,
                manifest,
                file_rec,
                source_last_updated=None,
                pipeline_version=pipeline_version,
                git_sha=git_sha,
                raw_page=raw_page,
            )
        )

    data_fields = [f.with_nullable(True) for f in arrow_schema(contract)]
    schema = pa.schema([*data_fields, *LINEAGE_FIELDS])
    try:
        table = pa.Table.from_pylist(county_rows, schema=schema)
    except (pa.ArrowInvalid, pa.ArrowTypeError) as exc:
        raise GcpParseError(f"cannot build table with contract schema: {exc}") from exc

    sorted_table = table.sort_by([(c, "ascending") for c in contract.primary_key])
    national_total_latest = kenya_totals.get("pop_2024") if kenya_totals else None
    extra_meta: dict[str, Any] = {
        "edition": "2025",
        "units": "persons",
        "price_basis": "projected_from_2019_census",
        "national_totals": kenya_totals or {},
    }

    return sorted_table, None, extra_failures, national_total_latest, extra_meta
