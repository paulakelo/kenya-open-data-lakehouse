from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict


class DatasetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in YAML fails loudly

    name: str
    source: str
    kind: Literal["http_json_paginated"]
    url: str  # must contain {indicator}
    indicators: list[str]
    params: dict[str, str | int]
    license: str
    attribution: str


def load_dataset_config(name: str, config_dir: Path) -> DatasetConfig:
    path = config_dir / f"{name}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"No dataset config at {path}")
    return DatasetConfig.model_validate(yaml.safe_load(path.read_text()))
