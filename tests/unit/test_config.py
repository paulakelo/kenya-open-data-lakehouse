from pathlib import Path

import pytest
from pydantic import ValidationError

from kenya_lakehouse.ingestion.config import (
    GeoBoundariesConfig,
    ManualFileConfig,
    WorldBankConfig,
    load_dataset_config,
)

DIR = Path("configs/datasets")


def test_real_configs_load_as_the_right_class():
    assert isinstance(load_dataset_config("worldbank_population", DIR), WorldBankConfig)
    assert isinstance(load_dataset_config("geoboundaries_kenya_adm1", DIR), GeoBoundariesConfig)
    assert isinstance(load_dataset_config("knbs_census2019_vol1", DIR), ManualFileConfig)


def test_unknown_kind_is_rejected(tmp_path):
    (tmp_path / "x.yaml").write_text("name: x\nsource: s\nkind: nope\nlicense: l\nattribution: a\n")
    with pytest.raises(ValidationError):
        load_dataset_config("x", tmp_path)
