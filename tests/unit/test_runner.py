import contextlib
import json
from datetime import UTC, datetime, timedelta

import httpx
import respx

from kenya_lakehouse.common.hashing import sha256_bytes
from kenya_lakehouse.ingestion.runner import run_ingestion

from .conftest import paged_handler

URL = "https://api.worldbank.org/v2/country/KE/indicator/SP.POP.TOTL"
T0 = datetime(2026, 10, 14, 9, 0, 0, tzinfo=UTC)


@respx.mock
def test_first_run_writes_files_and_manifest(cfg, tmp_path):  # type: ignore[no-untyped-def]
    respx.get(URL).mock(side_effect=paged_handler(2))
    result = run_ingestion(cfg, tmp_path, now=T0)
    assert result.status == "ingested"
    assert result.run_dir.name == "retrieved_at=20261014T090000Z"
    manifest = json.loads((result.run_dir / "_manifest.json").read_text())
    assert len(manifest["files"]) == 2
    for rec in manifest["files"]:  # manifest hashes must match bytes on disk
        data = (result.run_dir / rec["filename"]).read_bytes()
        assert sha256_bytes(data) == rec["sha256"] and len(data) == rec["bytes"]


@respx.mock
def test_identical_rerun_is_unchanged(cfg, tmp_path):  # type: ignore[no-untyped-def]
    respx.get(URL).mock(side_effect=paged_handler(2))
    first = run_ingestion(cfg, tmp_path, now=T0)
    second = run_ingestion(cfg, tmp_path, now=T0 + timedelta(hours=1))
    assert second.status == "unchanged" and second.run_dir == first.run_dir
    runs = list((tmp_path / "raw/worldbank/worldbank_population").glob("retrieved_at=*"))
    assert len(runs) == 1


@respx.mock
def test_changed_data_creates_new_run_and_keeps_old(cfg, tmp_path):  # type: ignore[no-untyped-def]
    respx.get(URL).mock(side_effect=paged_handler(1, value=1.0))
    first = run_ingestion(cfg, tmp_path, now=T0)
    respx.get(URL).mock(side_effect=paged_handler(1, value=2.0))
    second = run_ingestion(cfg, tmp_path, now=T0 + timedelta(days=1))
    assert second.status == "ingested" and second.run_dir != first.run_dir
    assert first.run_dir.exists()  # raw is immutable


@respx.mock
def test_fetch_failure_leaves_lake_untouched(cfg, tmp_path):  # type: ignore[no-untyped-def]
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["page"] == "2":
            return httpx.Response(404)
        return paged_handler(3)(request)

    respx.get(URL).mock(side_effect=handler)
    with contextlib.suppress(httpx.HTTPStatusError):
        run_ingestion(cfg, tmp_path, now=T0)
    assert not (tmp_path / "raw").exists()
