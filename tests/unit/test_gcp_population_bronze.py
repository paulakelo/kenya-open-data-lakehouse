from datetime import UTC, datetime
from pathlib import Path

import pytest

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.config import ManualFileConfig
from kenya_lakehouse.metadata.manifest import FileRecord, Manifest
from kenya_lakehouse.transformation.bronze_runner import build_bronze
from kenya_lakehouse.transformation.gcp_population_bronze import parse_gcp_population_pdf
from kenya_lakehouse.validation.contract import Contract, ContractViolation, load_contract

T0 = datetime(2026, 10, 14, 10, 0, 0, tzinfo=UTC)


def _make_pdf(pages_lines: list[list[tuple[str, float, float]]]) -> bytes:
    """Generate minimal valid PDF bytes in memory with exact text positions."""
    num_pages = len(pages_lines)
    kids_refs = " ".join(f"{3 + i * 2} 0 R" for i in range(num_pages))
    body = [
        "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj",
        f"2 0 obj\n<< /Type /Pages /Kids [{kids_refs}] /Count {num_pages} >>\nendobj",
    ]
    obj_idx = 3
    for lines in pages_lines:
        page_obj_id = obj_idx
        content_obj_id = obj_idx + 1
        obj_idx += 2
        stream_content = "BT\n/F1 9 Tf\n"
        for text, x, y in lines:
            safe_text = text.replace("(", r"\(").replace(")", r"\)")
            stream_content += f"{x} {y} Td ({safe_text}) Tj {-x} {-y} Td\n"
        stream_content += "ET\n"
        stream_bytes = stream_content.encode("latin1")
        body.append(
            f"{page_obj_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_obj_id} 0 R /Resources << /Font << /F1 1000 0 R >> >> >>\nendobj"
        )
        body.append(
            f"{content_obj_id} 0 obj\n<< /Length {len(stream_bytes)} >>\n"
            f"stream\n{stream_content}endstream\nendobj"
        )
    body.append("1000 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj")
    out = (
        "%PDF-1.4\n"
        + "\n".join(body)
        + "\nxref\n0 1\n0000000000 65535 f \n"
        + "trailer\n<< /Size 1001 /Root 1 0 R >>\nstartxref\n999\n%%EOF\n"
    )
    return out.encode("latin1")


def _setup_shared_raw_run(lake_root: Path, pdf_bytes: bytes) -> None:
    run_dir = lake_root / "raw" / "knbs" / "knbs_gcp2025" / f"retrieved_at={T0:%Y%m%dT%H%M%SZ}"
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


def _build_population_synthetic_pdf(
    count: int = 47,
    omit_kenya: bool = False,
    mismatch_diff: int = 0,
) -> bytes:
    lines: list[tuple[str, float, float]] = [
        (
            "Table 1: Population from 2019 Census and Projected Population for 2020-2024",
            50,
            760.0,
        ),
        ("2019 KPHC Projected Population", 50, 748.0),
        ("County Actual (2019) Land Area Density 2020 2021 2022 2023 2024", 50, 736.0),
    ]
    rows: list[tuple[str, int, float, int, list[int]]] = []
    for i in range(count):
        base = 300_000 + i * 25_000
        area = 1000.0 + i * 50.5
        density = round(base / area)
        proj = [base + 10_000 * y for y in range(1, 6)]
        rows.append((f"COUNTY_{i + 1:02d}", base, area, density, proj))

    y = 710.0
    if not omit_kenya:
        tot19 = sum(r[1] for r in rows)
        tot_area = sum(r[2] for r in rows)
        tot_proj = [sum(r[4][yr] for r in rows) for yr in range(5)]
        tot_proj[4] += mismatch_diff
        lines.append(
            (
                f"KENYA {tot19:,d} {tot_area:,.1f} 82 " + " ".join(f"{t:,d}" for t in tot_proj),
                50,
                y,
            )
        )
        y -= 12.0

    for name, p19, area, den, proj in rows:
        lines.append(
            (
                f"{name} {p19:,d} {area:,.1f} {den:,d} " + " ".join(f"{v:,d}" for v in proj),
                50,
                y,
            )
        )
        y -= 12.0

    return _make_pdf([lines])


@pytest.fixture
def pop_contract() -> Contract:
    return load_contract("knbs_gcp2025_population", Path("data_contracts"))


def _pop_cfg(pdf_bytes: bytes) -> ManualFileConfig:
    return ManualFileConfig(
        name="knbs_gcp2025_population",
        source="knbs",
        kind="manual_file",
        raw_dataset="knbs_gcp2025",
        source_url="https://example.com/gcp.pdf",
        filename="2025-Gross-County-Product.pdf",
        expected_sha256=sha256_bytes(pdf_bytes),
        license="UNVERIFIED",
        attribution="KNBS GCP 2025 Table 1",
    )


def test_gcp_population_bronze_happy_path(tmp_path: Path, pop_contract: Contract) -> None:
    pdf_bytes = _build_population_synthetic_pdf(count=47)
    _setup_shared_raw_run(tmp_path, pdf_bytes)
    cfg = _pop_cfg(pdf_bytes)

    res = build_bronze(cfg, pop_contract, tmp_path)
    assert res.status == "built"
    assert res.rows == 47
    bronze_dir = (
        tmp_path / "bronze" / "knbs" / "knbs_gcp2025_population" / "raw_run=20261014T100000Z"
    )
    assert (bronze_dir / "part-0.parquet").is_file()
    assert (bronze_dir / "_bronze_manifest.json").is_file()

    res2 = build_bronze(cfg, pop_contract, tmp_path)
    assert res2.status == "exists"


def test_gcp_population_missing_kenya_row_writes_nothing(
    tmp_path: Path, pop_contract: Contract
) -> None:
    pdf_bytes = _build_population_synthetic_pdf(count=47, omit_kenya=True)
    _setup_shared_raw_run(tmp_path, pdf_bytes)
    cfg = _pop_cfg(pdf_bytes)

    with pytest.raises(ContractViolation, match="missing printed KENYA national total row"):
        build_bronze(cfg, pop_contract, tmp_path)

    bronze_dir = (
        tmp_path / "bronze" / "knbs" / "knbs_gcp2025_population" / "raw_run=20261014T100000Z"
    )
    assert not bronze_dir.exists()


def test_gcp_population_reconciliation_mismatch_writes_nothing(
    tmp_path: Path, pop_contract: Contract
) -> None:
    pdf_bytes = _build_population_synthetic_pdf(count=47, mismatch_diff=500)
    _setup_shared_raw_run(tmp_path, pdf_bytes)
    cfg = _pop_cfg(pdf_bytes)

    with pytest.raises(ContractViolation, match="Table 1 2024 population reconciliation mismatch"):
        build_bronze(cfg, pop_contract, tmp_path)

    bronze_dir = (
        tmp_path / "bronze" / "knbs" / "knbs_gcp2025_population" / "raw_run=20261014T100000Z"
    )
    assert not bronze_dir.exists()


def test_gcp_population_row_bounds_46_and_48(tmp_path: Path, pop_contract: Contract) -> None:
    pdf_46 = _build_population_synthetic_pdf(count=46)
    _setup_shared_raw_run(tmp_path / "r46", pdf_46)
    with pytest.raises(ContractViolation, match="row count 46 outside"):
        build_bronze(_pop_cfg(pdf_46), pop_contract, tmp_path / "r46")

    pdf_48 = _build_population_synthetic_pdf(count=48)
    _setup_shared_raw_run(tmp_path / "r48", pdf_48)
    with pytest.raises(ContractViolation, match="row count 48 outside"):
        build_bronze(_pop_cfg(pdf_48), pop_contract, tmp_path / "r48")


def test_parse_gcp_population_pdf_counts() -> None:
    pdf_bytes = _build_population_synthetic_pdf(count=47)
    rows, totals = parse_gcp_population_pdf(pdf_bytes, "synthetic.pdf")
    assert len(rows) == 47
    assert totals is not None
    assert "pop_2024" in totals
