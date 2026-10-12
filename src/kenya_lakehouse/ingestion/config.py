from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class BaseDatasetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in YAML fails loudly

    name: str
    source: str
    license: str
    attribution: str


class WorldBankConfig(BaseDatasetConfig):
    kind: Literal["http_json_paginated"]
    url: str  # must contain {indicator}
    indicators: list[str]
    params: dict[str, str | int]


class GeoBoundariesConfig(BaseDatasetConfig):
    kind: Literal["geoboundaries_api"]
    api_url: str  # must contain {iso3} and {adm_level}
    iso3: str
    adm_level: str


# `kind` in the YAML decides which class validates the file.
DatasetConfig = Annotated[WorldBankConfig | GeoBoundariesConfig, Field(discriminator="kind")]
_adapter: TypeAdapter[WorldBankConfig | GeoBoundariesConfig] = TypeAdapter(DatasetConfig)


def load_dataset_config(name: str, config_dir: Path) -> WorldBankConfig | GeoBoundariesConfig:
    path = config_dir / f"{name}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"No dataset config at {path}")
    return _adapter.validate_python(yaml.safe_load(path.read_text()))
