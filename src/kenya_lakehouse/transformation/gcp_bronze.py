import io
import re
from datetime import date
from pathlib import Path
from typing import Any

import pdfplumber
import pyarrow as pa

from kenya_lakehouse.metadata.manifest import Manifest
from kenya_lakehouse.transformation.lineage import LINEAGE_FIELDS, lineage_values
from kenya_lakehouse.validation.contract import Contract, arrow_schema

TABLE_TITLE_REGEX = re.compile(
    r"Table\s+8\s*:\s*Gross\s+County\s+Product\s+at\s+Current\s+Prices",
    re.IGNORECASE,
)
HEADER_MARKER_REGEX = re.compile(r"County\s+2020", re.IGNORECASE)
ROW_PATTERN = re.compile(r"^(.+?)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$")
SKIP_SUBSTRINGS = [
    "current prices",
    "county 2020",
    "tracking the progress",
    "gross county product",
]
YEARS = [2020, 2021, 2022, 2023, 2024]
ROUNDING_TOLERANCE = 3  # Maximum allowed integer rounding drift across 47 county summands


class GcpParseError(Exception):
    """Raised when GCP PDF parsing fails."""


def _parse_int(raw: str, col_name: str, county_name: str, page_num: int, line_idx: int) -> int:
    cleaned = re.sub(r"[^\d]", "", raw)
    if not cleaned:
        raise GcpParseError(
            f"page {page_num} line {line_idx} ({county_name}): "
            f"expected numeric value for {col_name}, got {raw!r}"
        )
    return int(cleaned)


def parse_gcp_pdf(
    pdf_bytes: bytes,
    filename: str,
) -> tuple[list[dict[str, Any]], dict[str, int] | None]:
    """Parse Table 8 from Gross County Product 2025 PDF into county rows and national total row."""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        start_pno: int | None = None
        for idx, page in enumerate(pdf.pages, 1):
            txt = page.extract_text() or ""
            if TABLE_TITLE_REGEX.search(txt) and HEADER_MARKER_REGEX.search(txt):
                start_pno = idx
                break

        if start_pno is None:
            raise GcpParseError(f"{filename}: could not locate Table 8 in document")

        # Table 8 spans two consecutive pages
        t8_pages = [start_pno]
        if start_pno < len(pdf.pages):
            t8_pages.append(start_pno + 1)

        county_rows: list[dict[str, Any]] = []
        printed_totals: dict[str, int] | None = None

        for pno in t8_pages:
            page = pdf.pages[pno - 1]
            txt = page.extract_text() or ""
            lines = txt.split("\n")
            table_started = pno != t8_pages[0]

            for line_idx, line in enumerate(lines):
                line = line.strip()
                if not table_started:
                    if TABLE_TITLE_REGEX.search(line):
                        table_started = True
                    continue

                if not line:
                    continue

                lower_line = line.lower()
                if any(sub in lower_line for sub in SKIP_SUBSTRINGS):
                    continue
                if line.isdigit() and int(line) < 100:
                    continue

                m = ROW_PATTERN.match(line)
                if m:
                    raw_name, y20, y21, y22, y23, y24 = m.groups()
                    raw_name = raw_name.strip()
                    val_strs = [y20, y21, y22, y23, y24]

                    # Parse values
                    parsed_vals: dict[str, int] = {}
                    for yr, v_str in zip(YEARS, val_strs, strict=True):
                        parsed_vals[f"gcp_{yr}"] = _parse_int(
                            v_str, f"gcp_{yr}", raw_name, pno, line_idx
                        )

                    if raw_name.lower() == "total":
                        printed_totals = parsed_vals
                    else:
                        county_rows.append(
                            {
                                "county_name": raw_name,
                                **parsed_vals,
                                "_raw_page": pno,
                                "_raw_row": len(county_rows),
                            }
                        )
                elif line == "MARAKWET" or line.startswith("MARAKWET "):
                    # Handle two-line wrapped county name (ELGEYO/ MARAKWET)
                    if county_rows:
                        prev = county_rows[-1]["county_name"]
                        county_rows[-1]["county_name"] = f"{prev} {line}".strip()

    return county_rows, printed_totals


def build_table(
    raw_dir: Path,
    manifest: Manifest,
    contract: Contract,
    *,
    pipeline_version: str,
    git_sha: str | None,
) -> tuple[pa.Table, date | None, list[str], int | None, dict[str, Any]]:
    if not manifest.files:
        raise GcpParseError(f"manifest for {manifest.dataset} contains no files")

    file_rec = manifest.files[0]
    pdf_path = raw_dir / file_rec.filename
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Source PDF missing at {pdf_path}")

    pdf_bytes = pdf_path.read_bytes()
    county_rows, printed_totals = parse_gcp_pdf(pdf_bytes, file_rec.filename)

    extra_failures: list[str] = []
    if printed_totals is None:
        extra_failures.append("missing printed national total row in GCP Table 8")
    else:
        for yr in YEARS:
            col = f"gcp_{yr}"
            county_sum = sum(int(r[col]) for r in county_rows)
            printed_total = printed_totals[col]
            diff = county_sum - printed_total
            if abs(diff) > ROUNDING_TOLERANCE:
                extra_failures.append(
                    f"GCP {yr} reconciliation mismatch: county sum {county_sum} != "
                    f"printed total {printed_total} "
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
    national_total_latest = printed_totals.get("gcp_2024") if printed_totals else None
    extra_meta: dict[str, Any] = {
        "edition": "2025",
        "units": "KSh Million",
        "price_basis": "current",
        "national_totals": printed_totals or {},
    }

    return sorted_table, None, extra_failures, national_total_latest, extra_meta
