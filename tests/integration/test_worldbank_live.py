from pathlib import Path

import pytest

from kenya_lakehouse.ingestion.config import load_dataset_config
from kenya_lakehouse.ingestion.runner import run_ingestion


@pytest.mark.integration
def test_live_ingest_twice(tmp_path):  # type: ignore[no-untyped-def]
    cfg = load_dataset_config("worldbank_population", Path("configs/datasets"))
    assert run_ingestion(cfg, tmp_path).status == "ingested"
    assert run_ingestion(cfg, tmp_path).status == "unchanged"
