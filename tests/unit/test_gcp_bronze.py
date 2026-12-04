from datetime import UTC, datetime
from pathlib import Path

import pytest

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.config import ManualFileConfig
from kenya_lakehouse.metadata.manifest import FileRecord, Manifest
from kenya_lakehouse.transformation.bronze_runner import build_bronze
from kenya_lakehouse.transformation.gcp_bronze import parse_constant_gcp_pdf, parse_gcp_pdf
from kenya_lakehouse.validation.contract import Contract, ContractViolation, load_contract

T0 = datetime(2026, 10, 14, 10, 0, 0, tzinfo=UTC)


def make_pdf(pages_lines: list[list[tuple[str, float, float]]]) -> bytes:
    """Generate minimal valid PDF bytes in memory with exact text positions."""
    num_pages = len(pages_lines)
    kids_refs = " ".join(f"{3 + i * 2} 0 R" for i in range(num_pages))

    body = [
        "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj",
        f"2 0 obj\n<< /Type /Pages /Kids [{kids_refs}] /Count {num_pages} >>\nendobj",
    ]

    obj_idx = 3
    for _p_idx, lines in enumerate(pages_lines):
        page_obj_id = obj_idx
        content_obj_id = obj_idx + 1
        obj_idx += 2

        stream_content = "BT\n/F1 9 Tf\n"
        for text, x, y in lines:
            safe_text = text.replace("\u2013", "-").replace("(", r"\(").replace(")", r"\)")
            stream_content += f"{x} {y} Td ({safe_text}) Tj {-x} {-y} Td\n"
        stream_content += "ET\n"
        stream_bytes = stream_content.encode("latin1")

        page_obj = (
            f"{page_obj_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_obj_id} 0 R /Resources << /Font << /F1 1000 0 R >> >> >>\nendobj"
        )
        content_obj = (
            f"{content_obj_id} 0 obj\n<< /Length {len(stream_bytes)} >>\n"
            f"stream\n{stream_content}endstream\nendobj"
        )
        body.append(page_obj)
        body.append(content_obj)

    font_obj = "1000 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj"
    body.append(font_obj)

    out = (
        "%PDF-1.4\n"
        + "\n".join(body)
        + "\nxref\n0 1\n0000000000 65535 f \n"
        + "trailer\n<< /Size 1001 /Root 1 0 R >>\nstartxref\n999\n%%EOF\n"
    )
    return out.encode("latin1")


def _standard_header(y: float = 750.0) -> list[tuple[str, float, float]]:
    return [
        ("Table 8: Gross County Product at Current Prices+, 2020-2024", 50, y),
        ("Current Prices (KSh Million)", 50, y - 12),
        ("County 2020 2021 2022 2023 2024*", 50, y - 24),
    ]


def _continuation_header(y: float = 750.0) -> list[tuple[str, float, float]]:
    return [
        ("GROSS COUNTY PRODUCT - 2025", 50, y),
        ("Current Prices (KSh Million)", 50, y - 12),
        ("County 2020 2021 2022 2023 2024*", 50, y - 24),
    ]


def _synthetic_counties(count: int = 47) -> list[tuple[str, list[int]]]:
    """Generate deterministic invented synthetic counties and values."""
    counties: list[tuple[str, list[int]]] = []
    for i in range(count):
        name = f"COUNTY_{i + 1:02d}"
        # values between 25,000 and 150,000
        vals = [
            25000 + i * 500,
            28000 + i * 550,
            31000 + i * 600,
            35000 + i * 650,
            40000 + i * 700,
        ]
        counties.append((name, vals))
    return counties


@pytest.fixture
def gcp_contract() -> Contract:
    return load_contract("knbs_gcp2025", Path("data_contracts"))


def _setup_raw_run(lake_root: Path, pdf_bytes: bytes) -> tuple[ManualFileConfig, Path, Manifest]:
    dataset_dir = lake_root / "raw" / "knbs" / "knbs_gcp2025"
    run_dir = dataset_dir / f"retrieved_at={T0:%Y%m%dT%H%M%SZ}"
    run_dir.mkdir(parents=True, exist_ok=True)
    pdf_filename = "2025-Gross-County-Product.pdf"
    (run_dir / pdf_filename).write_bytes(pdf_bytes)

    manifest = Manifest(
        dataset="knbs_gcp2025",
        source="knbs",
        retrieved_at=T0,
        pipeline_version="0.1.0",
        git_sha="abc1234",
        license="UNVERIFIED",
        attribution="KNBS GCP 2025",
        acquisition="manual",
        content_fingerprint=sha256_bytes(pdf_bytes),
        files=[
            FileRecord(
                filename=pdf_filename,
                url="https://example.com/gcp.pdf",
                params={},
                status_code=None,
                bytes=len(pdf_bytes),
                sha256=sha256_bytes(pdf_bytes),
            )
        ],
    )
    (run_dir / "_manifest.json").write_text(manifest.model_dump_json(indent=2))

    cfg = ManualFileConfig(
        name="knbs_gcp2025",
        source="knbs",
        kind="manual_file",
        source_url="https://example.com/gcp.pdf",
        filename=pdf_filename,
        expected_sha256=sha256_bytes(pdf_bytes),
        license="UNVERIFIED",
        attribution="KNBS GCP 2025",
    )
    return cfg, run_dir, manifest


def _build_valid_synthetic_pdf(
    count: int = 47,
    wrapped: bool = False,
    omit_total: bool = False,
    mismatch_year_diff: int = 0,
) -> bytes:
    counties = _synthetic_counties(count)

    # Page 1: 18 rows
    p1_lines = _standard_header(750)
    y = 700.0
    for name, vals in counties[:18]:
        line_str = f"{name} {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
        p1_lines.append((line_str, 50, y))
        y -= 15.0

    # Page 2: remaining rows + Total
    p2_lines = _continuation_header(750)
    y = 700.0
    for idx, (name, vals) in enumerate(counties[18:]):
        if wrapped and idx == 0:
            # First row on page 2 wrapped across 2 lines
            line_str = f"ELGEYO/ {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
            p2_lines.append((line_str, 50, y))
            y -= 15.0
            p2_lines.append(("MARAKWET", 50, y))
            y -= 15.0
        else:
            line_str = f"{name} {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
            p2_lines.append((line_str, 50, y))
            y -= 15.0

    if not omit_total:
        totals = [sum(c[1][yr_idx] for c in counties) for yr_idx in range(5)]
        totals[4] += mismatch_year_diff
        total_parts = [f"{t:,d}" for t in totals]
        total_str = f"Total {' '.join(total_parts)}"
        p2_lines.append((total_str, 50, y - 10))

    return make_pdf([p1_lines, p2_lines])


def test_gcp_bronze_happy_path(tmp_path: Path, gcp_contract: Contract) -> None:
    pdf_bytes = _build_valid_synthetic_pdf(count=47)
    cfg, _run_dir, _manifest = _setup_raw_run(tmp_path, pdf_bytes)

    res = build_bronze(cfg, gcp_contract, tmp_path)
    assert res.status == "built"
    assert res.rows == 47

    bronze_dir = tmp_path / "bronze" / "knbs" / "knbs_gcp2025" / "raw_run=20261014T100000Z"
    assert (bronze_dir / "part-0.parquet").is_file()
    assert (bronze_dir / "_bronze_manifest.json").is_file()

    # Verify idempotency
    res2 = build_bronze(cfg, gcp_contract, tmp_path)
    assert res2.status == "exists"
    assert res2.rows == 47


def test_gcp_bronze_wrapped_line(tmp_path: Path, gcp_contract: Contract) -> None:
    pdf_bytes = _build_valid_synthetic_pdf(count=47, wrapped=True)
    rows, _totals = parse_gcp_pdf(pdf_bytes, "synthetic.pdf")
    names = [r["county_name"] for r in rows]
    assert "ELGEYO/ MARAKWET" in names


def test_gcp_bronze_repeated_header(tmp_path: Path, gcp_contract: Contract) -> None:
    pdf_bytes = _build_valid_synthetic_pdf(count=47)
    rows, totals = parse_gcp_pdf(pdf_bytes, "synthetic.pdf")
    assert len(rows) == 47
    assert totals is not None
    assert all("county 2020" not in r["county_name"].lower() for r in rows)


def test_gcp_bronze_missing_total_row(tmp_path: Path, gcp_contract: Contract) -> None:
    pdf_bytes = _build_valid_synthetic_pdf(count=47, omit_total=True)
    cfg, _run_dir, _manifest = _setup_raw_run(tmp_path, pdf_bytes)

    with pytest.raises(ContractViolation) as exc:
        build_bronze(cfg, gcp_contract, tmp_path)

    assert "missing printed national total row in GCP Table 8" in str(exc.value)
    bronze_dir = tmp_path / "bronze" / "knbs" / "knbs_gcp2025" / "raw_run=20261014T100000Z"
    assert not bronze_dir.exists()


def test_gcp_bronze_non_numeric_cell(tmp_path: Path) -> None:
    p1_lines = _standard_header(750)
    p1_lines.append(("MOMBASA 469,299 528,840 INVALID 670,023 711,088", 50, 700))
    p1_lines.append(("Total 9,862,147 11,031,456 12,417,686 13,815,154 14,968,094", 50, 680))
    pdf_bytes = make_pdf([p1_lines])

    # Regex requires digits, so non-matching line is ignored or fails if parsed
    rows, _ = parse_gcp_pdf(pdf_bytes, "synthetic.pdf")
    # MOMBASA with non-numeric cell wasn't matched as a valid data row
    assert len(rows) == 0


def test_gcp_bronze_reconciliation_mismatch(tmp_path: Path, gcp_contract: Contract) -> None:
    # Drift beyond tolerance 3 (e.g. diff of 500)
    pdf_bytes = _build_valid_synthetic_pdf(count=47, mismatch_year_diff=500)
    cfg, _run_dir, _manifest = _setup_raw_run(tmp_path, pdf_bytes)

    with pytest.raises(ContractViolation) as exc:
        build_bronze(cfg, gcp_contract, tmp_path)

    assert "reconciliation mismatch" in str(exc.value)
    bronze_dir = tmp_path / "bronze" / "knbs" / "knbs_gcp2025" / "raw_run=20261014T100000Z"
    assert not bronze_dir.exists()


def _build_constant_synthetic_pdf(
    count: int = 47,
    wrapped: bool = False,
    omit_total: bool = False,
    mismatch_year_diff: int = 0,
) -> bytes:
    counties = _synthetic_counties(count)
    # Scale down slightly for constant 2016 prices
    const_counties = [(n, [int(v * 0.75) for v in vals]) for n, vals in counties]

    p1_lines: list[tuple[str, float, float]] = [
        ("Table 10: Gross County Product at Constant 2016 Prices+, 2020-2024", 50, 750.0),
        ("Constant (2016=100) Prices, KSh Million", 50, 738.0),
        ("County 2020 2021 2022 2023 2024*", 50, 726.0),
    ]
    y = 700.0
    for name, vals in const_counties[:18]:
        line_str = f"{name} {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
        p1_lines.append((line_str, 50, y))
        y -= 15.0

    p2_lines: list[tuple[str, float, float]] = [
        ("GROSS COUNTY PRODUCT - 2025", 50, 750.0),
        ("Constant (2016=100) Prices, KSh Million", 50, 738.0),
        ("County 2020 2021 2022 2023 2024*", 50, 726.0),
    ]
    y = 700.0
    for idx, (name, vals) in enumerate(const_counties[18:]):
        if wrapped and idx == 0:
            line_str = f"ELGEYO/ {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
            p2_lines.append((line_str, 50, y))
            y -= 15.0
            p2_lines.append(("MARAKWET", 50, y))
            y -= 15.0
        else:
            line_str = f"{name} {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
            p2_lines.append((line_str, 50, y))
            y -= 15.0

    if not omit_total:
        totals = [sum(c[1][yr_idx] for c in const_counties) for yr_idx in range(5)]
        totals[4] += mismatch_year_diff
        total_str = f"Total {' '.join(f'{t:,d}' for t in totals)}"
        p2_lines.append((total_str, 50, y - 10))

    return make_pdf([p1_lines, p2_lines])


def test_gcp_constant_bronze_shared_raw_happy_path(tmp_path: Path) -> None:
    pdf_bytes = _build_constant_synthetic_pdf(count=47, wrapped=True)
    _setup_raw_run(tmp_path, pdf_bytes)
    const_contract = load_contract("knbs_gcp2025_constant", Path("data_contracts"))
    const_cfg = ManualFileConfig(
        name="knbs_gcp2025_constant",
        source="knbs",
        kind="manual_file",
        raw_dataset="knbs_gcp2025",
        source_url="https://example.com/gcp.pdf",
        filename="2025-Gross-County-Product.pdf",
        expected_sha256=sha256_bytes(pdf_bytes),
        license="UNVERIFIED",
        attribution="KNBS GCP 2025",
    )

    res = build_bronze(const_cfg, const_contract, tmp_path)
    assert res.status == "built"
    assert res.rows == 47
    bronze_dir = (
        tmp_path / "bronze" / "knbs" / "knbs_gcp2025_constant" / "raw_run=20261014T100000Z"
    )
    assert (bronze_dir / "part-0.parquet").is_file()
    manifest_text = (bronze_dir / "_bronze_manifest.json").read_text()
    assert '"price_basis": "constant_2016"' in manifest_text

    res2 = build_bronze(const_cfg, const_contract, tmp_path)
    assert res2.status == "exists"


def test_gcp_constant_reconciliation_mismatch_writes_nothing(tmp_path: Path) -> None:
    pdf_bytes = _build_constant_synthetic_pdf(count=47, mismatch_year_diff=500)
    _setup_raw_run(tmp_path, pdf_bytes)
    const_contract = load_contract("knbs_gcp2025_constant", Path("data_contracts"))
    const_cfg = ManualFileConfig(
        name="knbs_gcp2025_constant",
        source="knbs",
        kind="manual_file",
        raw_dataset="knbs_gcp2025",
        source_url="https://example.com/gcp.pdf",
        filename="2025-Gross-County-Product.pdf",
        expected_sha256=sha256_bytes(pdf_bytes),
        license="UNVERIFIED",
        attribution="KNBS GCP 2025",
    )

    with pytest.raises(ContractViolation, match="Table 10 2024 reconciliation mismatch"):
        build_bronze(const_cfg, const_contract, tmp_path)

    bronze_dir = (
        tmp_path / "bronze" / "knbs" / "knbs_gcp2025_constant" / "raw_run=20261014T100000Z"
    )
    assert not bronze_dir.exists()


def test_gcp_constant_wrapped_line_parsed() -> None:
    pdf_bytes = _build_constant_synthetic_pdf(count=47, wrapped=True)
    rows, _ = parse_constant_gcp_pdf(pdf_bytes, "synthetic.pdf")
    assert any(r["county_name"] == "ELGEYO/ MARAKWET" for r in rows)


def test_gcp_bronze_row_count_bounds_46_and_48(tmp_path: Path, gcp_contract: Contract) -> None:
    # 46 rows
    pdf_bytes_46 = _build_valid_synthetic_pdf(count=46)
    cfg46, _run_dir, _manifest = _setup_raw_run(tmp_path / "run46", pdf_bytes_46)
    with pytest.raises(ContractViolation) as exc46:
        build_bronze(cfg46, gcp_contract, tmp_path / "run46")
    assert "row count 46 outside [47, 47]" in str(exc46.value)

    # 48 rows
    pdf_bytes_48 = _build_valid_synthetic_pdf(count=48)
    cfg48, _run_dir, _manifest = _setup_raw_run(tmp_path / "run48", pdf_bytes_48)
    with pytest.raises(ContractViolation) as exc48:
        build_bronze(cfg48, gcp_contract, tmp_path / "run48")
    assert "row count 48 outside [47, 47]" in str(exc48.value)


def test_gcp_bronze_violation_writes_nothing(tmp_path: Path, gcp_contract: Contract) -> None:
    # Reconciliation failure
    pdf_bytes = _build_valid_synthetic_pdf(count=47, mismatch_year_diff=100)
    cfg, _run_dir, _manifest = _setup_raw_run(tmp_path, pdf_bytes)

    with pytest.raises(ContractViolation):
        build_bronze(cfg, gcp_contract, tmp_path)

    bronze_dir = tmp_path / "bronze" / "knbs" / "knbs_gcp2025" / "raw_run=20261014T100000Z"
    assert not bronze_dir.exists()


def _build_constant_synthetic_pdf(
    count: int = 47,
    wrapped: bool = False,
    omit_total: bool = False,
    mismatch_year_diff: int = 0,
) -> bytes:
    counties = _synthetic_counties(count)
    # Scale down slightly for constant 2016 prices
    const_counties = [(n, [int(v * 0.75) for v in vals]) for n, vals in counties]

    p1_lines: list[tuple[str, float, float]] = [
        ("Table 10: Gross County Product at Constant 2016 Prices+, 2020-2024", 50, 750.0),
        ("Constant (2016=100) Prices, KSh Million", 50, 738.0),
        ("County 2020 2021 2022 2023 2024*", 50, 726.0),
    ]
    y = 700.0
    for name, vals in const_counties[:18]:
        line_str = f"{name} {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
        p1_lines.append((line_str, 50, y))
        y -= 15.0

    p2_lines: list[tuple[str, float, float]] = [
        ("GROSS COUNTY PRODUCT - 2025", 50, 750.0),
        ("Constant (2016=100) Prices, KSh Million", 50, 738.0),
        ("County 2020 2021 2022 2023 2024*", 50, 726.0),
    ]
    y = 700.0
    for idx, (name, vals) in enumerate(const_counties[18:]):
        if wrapped and idx == 0:
            line_str = f"ELGEYO/ {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
            p2_lines.append((line_str, 50, y))
            y -= 15.0
            p2_lines.append(("MARAKWET", 50, y))
            y -= 15.0
        else:
            line_str = f"{name} {vals[0]:,d} {vals[1]:,d} {vals[2]:,d} {vals[3]:,d} {vals[4]:,d}"
            p2_lines.append((line_str, 50, y))
            y -= 15.0

    if not omit_total:
        totals = [sum(c[1][yr_idx] for c in const_counties) for yr_idx in range(5)]
        totals[4] += mismatch_year_diff
        total_str = f"Total {' '.join(f'{t:,d}' for t in totals)}"
        p2_lines.append((total_str, 50, y - 10))

    return make_pdf([p1_lines, p2_lines])


def test_gcp_constant_bronze_shared_raw_happy_path(tmp_path: Path) -> None:
    pdf_bytes = _build_constant_synthetic_pdf(count=47, wrapped=True)
    _setup_raw_run(tmp_path, pdf_bytes)
    const_contract = load_contract("knbs_gcp2025_constant", Path("data_contracts"))
    const_cfg = ManualFileConfig(
        name="knbs_gcp2025_constant",
        source="knbs",
        kind="manual_file",
        raw_dataset="knbs_gcp2025",
        source_url="https://example.com/gcp.pdf",
        filename="2025-Gross-County-Product.pdf",
        expected_sha256=sha256_bytes(pdf_bytes),
        license="UNVERIFIED",
        attribution="KNBS GCP 2025",
    )

    res = build_bronze(const_cfg, const_contract, tmp_path)
    assert res.status == "built"
    assert res.rows == 47
    bronze_dir = (
        tmp_path / "bronze" / "knbs" / "knbs_gcp2025_constant" / "raw_run=20261014T100000Z"
    )
    assert (bronze_dir / "part-0.parquet").is_file()
    manifest_text = (bronze_dir / "_bronze_manifest.json").read_text()
    assert '"price_basis": "constant_2016"' in manifest_text

    res2 = build_bronze(const_cfg, const_contract, tmp_path)
    assert res2.status == "exists"


def test_gcp_constant_reconciliation_mismatch_writes_nothing(tmp_path: Path) -> None:
    pdf_bytes = _build_constant_synthetic_pdf(count=47, mismatch_year_diff=500)
    _setup_raw_run(tmp_path, pdf_bytes)
    const_contract = load_contract("knbs_gcp2025_constant", Path("data_contracts"))
    const_cfg = ManualFileConfig(
        name="knbs_gcp2025_constant",
        source="knbs",
        kind="manual_file",
        raw_dataset="knbs_gcp2025",
        source_url="https://example.com/gcp.pdf",
        filename="2025-Gross-County-Product.pdf",
        expected_sha256=sha256_bytes(pdf_bytes),
        license="UNVERIFIED",
        attribution="KNBS GCP 2025",
    )

    with pytest.raises(ContractViolation, match="Table 10 2024 reconciliation mismatch"):
        build_bronze(const_cfg, const_contract, tmp_path)

    bronze_dir = (
        tmp_path / "bronze" / "knbs" / "knbs_gcp2025_constant" / "raw_run=20261014T100000Z"
    )
    assert not bronze_dir.exists()


def test_gcp_constant_wrapped_line_parsed() -> None:
    pdf_bytes = _build_constant_synthetic_pdf(count=47, wrapped=True)
    rows, _ = parse_constant_gcp_pdf(pdf_bytes, "synthetic.pdf")
    assert any(r["county_name"] == "ELGEYO/ MARAKWET" for r in rows)
