from datetime import UTC, datetime
from pathlib import Path

import pytest

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.config import ManualFileConfig
from kenya_lakehouse.metadata.manifest import FileRecord, Manifest
from kenya_lakehouse.transformation.bronze_runner import build_bronze
from kenya_lakehouse.transformation.census_bronze import CensusParseError, parse_census_pdf
from kenya_lakehouse.validation.contract import Contract, ContractViolation, load_contract

T0 = datetime(2026, 10, 14, 9, 0, 0, tzinfo=UTC)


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
            safe_text = text.replace("(", r"\(").replace(")", r"\)")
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
        ("Table 2. 2: Distribution of Population by Sex and County", 50, y),
        ("Sex", 200, y - 10),
        ("National/ County", 50, y - 20),
        ("Male", 200, y - 20),
        ("Female", 270, y - 20),
        ("Intersex", 330, y - 20),
        ("Total", 390, y - 20),
    ]


@pytest.fixture
def census_contract() -> Contract:
    return load_contract("knbs_census2019_vol1", Path("data_contracts"))


def _setup_raw_run(lake_root: Path, pdf_bytes: bytes) -> tuple[ManualFileConfig, Path, Manifest]:
    dataset_dir = lake_root / "raw" / "knbs" / "knbs_census2019_vol1"
    run_dir = dataset_dir / f"retrieved_at={T0:%Y%m%dT%H%M%SZ}"
    run_dir.mkdir(parents=True, exist_ok=True)
    pdf_filename = "2019-census-volume-1.pdf"
    (run_dir / pdf_filename).write_bytes(pdf_bytes)

    manifest = Manifest(
        dataset="knbs_census2019_vol1",
        source="knbs",
        retrieved_at=T0,
        pipeline_version="0.1.0",
        git_sha="abc1234",
        license="UNVERIFIED",
        attribution="KNBS Test",
        acquisition="manual",
        content_fingerprint=sha256_bytes(pdf_bytes),
        files=[
            FileRecord(
                filename=pdf_filename,
                url="https://example.com/test.pdf",
                params={},
                status_code=None,
                bytes=len(pdf_bytes),
                sha256=sha256_bytes(pdf_bytes),
            )
        ],
    )
    (run_dir / "_manifest.json").write_text(manifest.model_dump_json(indent=2))

    cfg = ManualFileConfig(
        name="knbs_census2019_vol1",
        source="knbs",
        kind="manual_file",
        source_url="https://example.com/test.pdf",
        filename=pdf_filename,
        expected_sha256=sha256_bytes(pdf_bytes),
        license="UNVERIFIED",
        attribution="KNBS Test",
    )
    return cfg, run_dir, manifest


def test_happy_path_all_47_counties(tmp_path: Path, census_contract: Contract) -> None:
    # 47 counties: male=10,000, female=10,000, intersex=10, total=20,010
    total_m = 47 * 10000
    total_f = 47 * 10000
    total_i = 47 * 10
    total_all = 47 * 20010

    lines = _standard_header()
    lines.extend(
        [
            ("Kenya", 50, 710),
            (str(total_m), 200, 710),
            (str(total_f), 270, 710),
            (str(total_i), 330, 710),
            (str(total_all), 390, 710),
        ]
    )
    for idx in range(47):
        y = 690 - idx * 10
        lines.extend(
            [
                (f"County{idx:02d}...............", 50, y),
                ("10,000", 200, y),
                ("10,000", 270, y),
                ("10", 330, y),
                ("20,010", 390, y),
            ]
        )

    pdf_bytes = make_pdf([lines])
    cfg, _run_dir, _manifest = _setup_raw_run(tmp_path, pdf_bytes)

    result = build_bronze(cfg, census_contract, tmp_path, now=T0)
    assert result.status == "built"
    assert result.rows == 47

    # Check manifest has national_total
    manifest_data = (result.bronze_dir / "_bronze_manifest.json").read_text()
    assert f'"national_total": {total_all}' in manifest_data


def test_dot_leaders_and_commas_handled(tmp_path: Path) -> None:
    lines = _standard_header()
    lines.extend(
        [
            ("Kenya...........................", 50, 710),
            ("1 ,000", 200, 710),
            ("2 ,000", 270, 710),
            ("5", 330, 710),
            ("3 ,005", 390, 710),
            ("Mombasa City....................", 50, 690),
            ("1 ,000", 200, 690),
            ("2 ,000", 270, 690),
            ("5", 330, 690),
            ("3 ,005", 390, 690),
        ]
    )
    pdf_bytes = make_pdf([lines])
    counties, nat = parse_census_pdf(pdf_bytes, "test.pdf")
    assert nat == {"male": 1000, "female": 2000, "intersex": 5, "total": 3005}
    assert len(counties) == 1
    assert counties[0]["county_name"] == "Mombasa City"
    assert counties[0]["total"] == 3005


def test_wrapped_line_handled(tmp_path: Path) -> None:
    lines = _standard_header()
    lines.extend(
        [
            ("Kenya", 50, 710),
            ("100", 200, 710),
            ("100", 270, 710),
            ("10", 330, 710),
            ("210", 390, 710),
            ("Trans Nzoia", 50, 690),  # Line 1: name only
            ("North Part..............", 50, 678),  # Line 2: continuation of name + numbers
            ("100", 200, 678),
            ("100", 270, 678),
            ("10", 330, 678),
            ("210", 390, 678),
        ]
    )
    pdf_bytes = make_pdf([lines])
    counties, _ = parse_census_pdf(pdf_bytes, "test.pdf")
    assert len(counties) == 1
    assert counties[0]["county_name"] == "Trans Nzoia North Part"


def test_header_repeated_on_continuation_page() -> None:
    page1 = _standard_header()
    page1.extend(
        [
            ("Kenya", 50, 710),
            ("200", 200, 710),
            ("200", 270, 710),
            ("20", 330, 710),
            ("420", 390, 710),
            ("CountyA", 50, 690),
            ("100", 200, 690),
            ("100", 270, 690),
            ("10", 330, 690),
            ("210", 390, 690),
        ]
    )

    page2 = [
        ("Table 2. 2: Distribution of Population by Sex and County Cont'd", 50, 750),
        ("Sex", 200, 740),
        ("National/ County Male Female Intersex Total", 50, 730),
        ("CountyB", 50, 710),
        ("100", 200, 710),
        ("100", 270, 710),
        ("10", 330, 710),
        ("210", 390, 710),
    ]

    pdf_bytes = make_pdf([page1, page2])
    counties, nat = parse_census_pdf(pdf_bytes, "test.pdf")
    assert nat["total"] == 420
    assert [c["county_name"] for c in counties] == ["CountyA", "CountyB"]


def test_missing_national_row_raises_error() -> None:
    lines = _standard_header()
    lines.extend(
        [
            ("CountyA", 50, 690),
            ("100", 200, 690),
            ("100", 270, 690),
            ("10", 330, 690),
            ("210", 390, 690),
        ]
    )
    pdf_bytes = make_pdf([lines])
    with pytest.raises(CensusParseError, match="missing national 'Kenya' summary row"):
        parse_census_pdf(pdf_bytes, "test.pdf")


def test_non_numeric_number_raises_error() -> None:
    lines = _standard_header()
    lines.extend(
        [
            ("Kenya", 50, 710),
            ("100", 200, 710),
            ("100", 270, 710),
            ("10", 330, 710),
            ("210", 390, 710),
            ("CountyA", 50, 690),
            ("N/A", 200, 690),
            ("100", 270, 690),
            ("10", 330, 690),
            ("210", 390, 690),
        ]
    )
    pdf_bytes = make_pdf([lines])
    with pytest.raises(CensusParseError, match="expected numeric value for male"):
        parse_census_pdf(pdf_bytes, "test.pdf")


def test_national_total_mismatch_reported_as_contract_failure(
    tmp_path: Path, census_contract: Contract
) -> None:
    lines = _standard_header()
    lines.extend(
        [
            ("Kenya", 50, 710),
            ("999999", 200, 710),  # Wrong national total
            ("999999", 270, 710),
            ("999999", 330, 710),
            ("2999997", 390, 710),
        ]
    )
    for idx in range(47):
        y = 690 - idx * 10
        lines.extend(
            [
                (f"County{idx:02d}", 50, y),
                ("10000", 200, y),
                ("10000", 270, y),
                ("10", 330, y),
                ("20010", 390, y),
            ]
        )
    pdf_bytes = make_pdf([lines])
    cfg, _run_dir, _manifest = _setup_raw_run(tmp_path, pdf_bytes)

    with pytest.raises(ContractViolation) as exc_info:
        build_bronze(cfg, census_contract, tmp_path, now=T0)

    msg = str(exc_info.value)
    assert "national male reconciliation failed" in msg
    assert "national total reconciliation failed" in msg
    # Atomicity: bronze directory must NOT exist on failure
    assert not (tmp_path / "bronze" / "knbs" / "knbs_census2019_vol1").exists()


def test_row_count_violation_flagged_and_writes_nothing(
    tmp_path: Path, census_contract: Contract
) -> None:
    # Only 46 counties (should be 47)
    lines = _standard_header()
    lines.extend(
        [
            ("Kenya", 50, 710),
            ("460000", 200, 710),
            ("460000", 270, 710),
            ("460", 330, 710),
            ("920460", 390, 710),
        ]
    )
    for idx in range(46):
        y = 690 - idx * 10
        lines.extend(
            [
                (f"County{idx:02d}", 50, y),
                ("10000", 200, y),
                ("10000", 270, y),
                ("10", 330, y),
                ("20010", 390, y),
            ]
        )
    pdf_bytes = make_pdf([lines])
    cfg, _run_dir, _manifest = _setup_raw_run(tmp_path, pdf_bytes)

    with pytest.raises(ContractViolation) as exc_info:
        build_bronze(cfg, census_contract, tmp_path, now=T0)

    assert "row count 46 outside [47, 47]" in str(exc_info.value)
    assert not (tmp_path / "bronze" / "knbs" / "knbs_census2019_vol1").exists()
