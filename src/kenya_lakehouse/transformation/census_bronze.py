import io
import re
from pathlib import Path
from typing import Any

import pdfplumber
import pyarrow as pa

from kenya_lakehouse.metadata.manifest import Manifest
from kenya_lakehouse.transformation.lineage import LINEAGE_FIELDS, lineage_values
from kenya_lakehouse.validation.contract import Contract, arrow_schema

TABLE_HEADING_REGEX = re.compile(
    r"Table\s+2\.\s*2\s*:\s*Distribution\s+of\s+Population\s+by\s+Sex\s+and\s+County",
    re.IGNORECASE,
)
CONTINUATION_REGEX = re.compile(
    r"Table\s+2\.\s*2\s*:\s*Distribution\s+of\s+Population\s+by\s+Sex\s+and\s+County[^\n]*Cont",
    re.IGNORECASE,
)
NEXT_SECTION_REGEX = re.compile(
    r"(Table\s+2\.\s*[3-9]|Figure\s+2\.\s*\d+|Chapter\s+\d+)",
    re.IGNORECASE,
)
HEADER_TOKENS = {
    "national",
    "county",
    "sex",
    "male",
    "female",
    "intersex",
    "total",
    "cont’d",
    "cont'd",
}


class CensusParseError(Exception):
    """Raised when census PDF parsing fails."""


def _parse_int(raw: str, col_name: str, county_name: str, page_num: int, line_idx: int) -> int:
    cleaned = re.sub(r"[^\d]", "", raw)
    if not cleaned:
        raise CensusParseError(
            f"page {page_num} line {line_idx} ({county_name}): "
            f"expected numeric value for {col_name}, got {raw!r}"
        )
    return int(cleaned)


def parse_census_pdf(
    pdf_bytes: bytes,
    filename: str,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Parse Table 2.2 from Census Volume 1 PDF bytes into county rows and national summary row."""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        start_idx: int | None = None
        for idx, page in enumerate(pdf.pages):
            txt = page.extract_text() or ""
            if TABLE_HEADING_REGEX.search(txt):
                lower_txt = txt.lower()
                if all(h in lower_txt for h in ["male", "female", "intersex", "total"]):
                    start_idx = idx
                    break

        if start_idx is None:
            raise CensusParseError(f"{filename}: could not find Table 2.2 heading and headers")

        pages_to_process = [start_idx]
        for next_idx in range(start_idx + 1, len(pdf.pages)):
            txt = pdf.pages[next_idx].extract_text() or ""
            if NEXT_SECTION_REGEX.search(txt):
                break
            if CONTINUATION_REGEX.search(txt) or (
                "table 2" in txt.lower() and "cont" in txt.lower()
            ):
                pages_to_process.append(next_idx)
            else:
                break

        county_rows: list[dict[str, Any]] = []
        national_row: dict[str, int] | None = None
        pending_name: str = ""
        row_counter = 0

        for page_idx in pages_to_process:
            page = pdf.pages[page_idx]
            page_num = page_idx + 1
            words = page.extract_words()

            lines_by_top: dict[float, list[dict[str, Any]]] = {}
            for w in words:
                top = round(float(w["top"]), 1)
                matched_line = False
                for k in lines_by_top:
                    if abs(k - top) <= 3.5:
                        lines_by_top[k].append(w)
                        matched_line = True
                        break
                if not matched_line:
                    lines_by_top[top] = [w]

            table_started = False
            for top in sorted(lines_by_top):
                line = lines_by_top[top]
                line_text = " ".join(w["text"] for w in line)

                if TABLE_HEADING_REGEX.search(line_text) or CONTINUATION_REGEX.search(line_text):
                    table_started = True
                    continue
                if not table_started and len(pages_to_process) == 1:
                    continue
                if NEXT_SECTION_REGEX.search(line_text):
                    break

                tokens_lower = {w["text"].lower().strip(".:;,") for w in line}
                if (
                    tokens_lower.issubset(HEADER_TOKENS)
                    or "national/ county" in line_text.lower()
                    or line_text.strip().lower() == "county"
                ):
                    continue

                name_words = [w for w in line if any(c.isalpha() for c in w["text"])]
                num_words = [w for w in line if not any(c.isalpha() for c in w["text"])]

                raw_name = " ".join(w["text"] for w in name_words)
                cleaned_name = re.sub(r"[\.…]+", "", raw_name).strip()

                if pending_name:
                    cleaned_name = (
                        f"{pending_name} {cleaned_name}" if cleaned_name else pending_name
                    )
                    pending_name = ""

                if not num_words:
                    if cleaned_name and cleaned_name.lower() != "county":
                        pending_name = cleaned_name
                    continue

                if not cleaned_name or cleaned_name.lower() in {"county", "national/ county"}:
                    continue

                male_words = [w for w in num_words if float(w["x1"]) <= 245]
                female_words = [w for w in num_words if 245 < float(w["x1"]) <= 310]
                intersex_words = [w for w in num_words if 310 < float(w["x1"]) <= 370]
                total_words = [w for w in num_words if float(w["x1"]) > 370]

                raw_m = "".join(w["text"] for w in male_words)
                raw_f = "".join(w["text"] for w in female_words)
                raw_i = "".join(w["text"] for w in intersex_words)
                raw_tot = "".join(w["text"] for w in total_words)

                m = _parse_int(raw_m, "male", cleaned_name, page_num, row_counter)
                f = _parse_int(raw_f, "female", cleaned_name, page_num, row_counter)
                i = _parse_int(raw_i, "intersex", cleaned_name, page_num, row_counter)
                tot = _parse_int(raw_tot, "total", cleaned_name, page_num, row_counter)

                if cleaned_name.lower() == "kenya":
                    national_row = {"male": m, "female": f, "intersex": i, "total": tot}
                else:
                    county_rows.append(
                        {
                            "county_name": cleaned_name,
                            "male": m,
                            "female": f,
                            "intersex": i,
                            "total": tot,
                            "_raw_page": page_num,
                            "_raw_row": row_counter,
                        }
                    )
                    row_counter += 1

        if national_row is None:
            raise CensusParseError(f"{filename}: missing national 'Kenya' summary row")

        return county_rows, national_row


def build_table(
    raw_dir: Path,
    manifest: Manifest,
    contract: Contract,
    *,
    pipeline_version: str,
    git_sha: str | None,
) -> tuple[pa.Table, None, list[str], int]:
    """Parse Table 2.2 from the raw PDF, reconcile national totals, and return Arrow table."""
    rec = manifest.files[0]
    pdf_bytes = (raw_dir / rec.filename).read_bytes()
    county_rows, national_row = parse_census_pdf(pdf_bytes, rec.filename)

    extra_failures: list[str] = []
    sum_male = sum(r["male"] for r in county_rows)
    sum_female = sum(r["female"] for r in county_rows)
    sum_intersex = sum(r["intersex"] for r in county_rows)
    sum_total = sum(r["total"] for r in county_rows)

    if sum_male != national_row["male"]:
        extra_failures.append(
            f"national male reconciliation failed: sum of counties ({sum_male}) != "
            f"PDF national total ({national_row['male']})"
        )
    if sum_female != national_row["female"]:
        extra_failures.append(
            f"national female reconciliation failed: sum of counties ({sum_female}) != "
            f"PDF national total ({national_row['female']})"
        )
    if sum_intersex != national_row["intersex"]:
        extra_failures.append(
            f"national intersex reconciliation failed: sum of counties ({sum_intersex}) != "
            f"PDF national total ({national_row['intersex']})"
        )
    if sum_total != national_row["total"]:
        extra_failures.append(
            f"national total reconciliation failed: sum of counties ({sum_total}) != "
            f"PDF national total ({national_row['total']})"
        )

    for row in county_rows:
        raw_page = row.pop("_raw_page")
        row.update(
            lineage_values(
                raw_dir,
                manifest,
                rec,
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
        raise CensusParseError(f"cannot build table with contract schema: {exc}") from exc

    sorted_table = table.sort_by([(c, "ascending") for c in contract.primary_key])
    return sorted_table, None, extra_failures, national_row["total"]
