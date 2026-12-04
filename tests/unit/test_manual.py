import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.config import ManualFileConfig
from kenya_lakehouse.ingestion.manual import ManualFileError, load_manual_file
from kenya_lakehouse.ingestion.runner import run_ingestion

PDF_CONTENT = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
HTML_CONTENT = b"<!DOCTYPE html><html><body>Error 404</body></html>"
XLSX_CONTENT = b"PK\x03\x04\x14\x00\x00\x00"

T0 = datetime(2026, 10, 14, 9, 0, 0, tzinfo=UTC)


@pytest.fixture
def manual_cfg() -> ManualFileConfig:
    return ManualFileConfig(
        name="test_manual_doc",
        source="knbs",
        kind="manual_file",
        source_url="https://example.com/data.pdf",
        filename="data.pdf",
        expected_sha256=sha256_bytes(PDF_CONTENT),
        license="UNVERIFIED",
        attribution="Test attribution",
    )


def test_no_file_provided_raises_actionable_error(manual_cfg: ManualFileConfig) -> None:
    with pytest.raises(ManualFileError, match="requires manual download"):
        load_manual_file(manual_cfg, None)


def test_missing_local_file_path_raises_error(manual_cfg: ManualFileConfig, tmp_path: Path) -> None:
    non_existent = tmp_path / "does_not_exist.pdf"
    with pytest.raises(ManualFileError, match="Manual file not found"):
        load_manual_file(manual_cfg, non_existent)


def test_html_as_pdf_rejected_by_magic_bytes(manual_cfg: ManualFileConfig, tmp_path: Path) -> None:
    fake_pdf = tmp_path / "saved_page.pdf"
    fake_pdf.write_bytes(HTML_CONTENT)
    with pytest.raises(ManualFileError, match="not a valid PDF"):
        load_manual_file(manual_cfg, fake_pdf)


def test_invalid_xlsx_magic_bytes_rejected(tmp_path: Path) -> None:
    cfg = ManualFileConfig(
        name="test_xlsx",
        source="knbs",
        kind="manual_file",
        source_url="https://example.com/data.xlsx",
        filename="data.xlsx",
        expected_sha256=None,
        license="UNVERIFIED",
        attribution="Test attribution",
    )
    fake_xlsx = tmp_path / "data.xlsx"
    fake_xlsx.write_bytes(b"not a zip archive")
    with pytest.raises(ManualFileError, match="not a valid XLSX"):
        load_manual_file(cfg, fake_xlsx)


def test_pinned_hash_mismatch_raises_error(manual_cfg: ManualFileConfig, tmp_path: Path) -> None:
    valid_pdf = tmp_path / "data.pdf"
    valid_pdf.write_bytes(PDF_CONTENT + b"\n%extra")
    with pytest.raises(ManualFileError, match="SHA-256 mismatch"):
        load_manual_file(manual_cfg, valid_pdf)


def test_pinned_hash_match_accepted_with_status_code_none(
    manual_cfg: ManualFileConfig, tmp_path: Path
) -> None:
    valid_pdf = tmp_path / "data.pdf"
    valid_pdf.write_bytes(PDF_CONTENT)
    files = load_manual_file(manual_cfg, valid_pdf)
    assert len(files) == 1
    assert files[0].filename == "data.pdf"
    assert files[0].status_code is None
    assert files[0].content == PDF_CONTENT


def test_unpinned_hash_logs_warning(
    manual_cfg: ManualFileConfig, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cfg = manual_cfg.model_copy(update={"expected_sha256": None})
    valid_pdf = tmp_path / "data.pdf"
    valid_pdf.write_bytes(PDF_CONTENT)
    with caplog.at_level(logging.WARNING):
        files = load_manual_file(cfg, valid_pdf)
    assert len(files) == 1
    assert sha256_bytes(PDF_CONTENT) in caplog.text
    assert "has no pinned expected_sha256" in caplog.text


def test_manual_runner_end_to_end(manual_cfg: ManualFileConfig, tmp_path: Path) -> None:
    lake_root = tmp_path / "lake"
    pdf_file = tmp_path / "input.pdf"
    pdf_file.write_bytes(PDF_CONTENT)

    # 1. Ingest
    res1 = run_ingestion(manual_cfg, lake_root, now=T0, local_file=pdf_file)
    assert res1.status == "ingested"
    assert res1.run_dir.name == "retrieved_at=20261014T090000Z"

    manifest_json = json.loads((res1.run_dir / "_manifest.json").read_text())
    assert manifest_json["acquisition"] == "manual"
    assert len(manifest_json["files"]) == 1
    assert manifest_json["files"][0]["status_code"] is None
    assert manifest_json["files"][0]["sha256"] == sha256_bytes(PDF_CONTENT)

    # 2. Identical rerun is unchanged
    res2 = run_ingestion(
        manual_cfg,
        lake_root,
        now=T0 + timedelta(hours=1),
        local_file=pdf_file,
    )
    assert res2.status == "unchanged"
    assert res2.run_dir == res1.run_dir

    # 3. Changed bytes create new run and keep old
    changed_pdf = tmp_path / "changed.pdf"
    new_content = PDF_CONTENT + b"\n%modified"
    changed_pdf.write_bytes(new_content)
    changed_cfg = manual_cfg.model_copy(update={"expected_sha256": sha256_bytes(new_content)})

    res3 = run_ingestion(
        changed_cfg,
        lake_root,
        now=T0 + timedelta(days=1),
        local_file=changed_pdf,
    )
    assert res3.status == "ingested"
    assert res3.run_dir != res1.run_dir
    assert res1.run_dir.exists()


def test_cli_rejects_direct_ingest_on_shared_raw_dataset(tmp_path: Path, monkeypatch) -> None:
    from kenya_lakehouse.cli import main

    monkeypatch.setenv("LAKE_ROOT", str(tmp_path))
    monkeypatch.setenv("LAKE_URI", str(tmp_path))
    exit_code = main(["ingest", "knbs_gcp2025_constant"])
    assert exit_code == 1
