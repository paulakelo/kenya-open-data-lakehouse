from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Reads LAKE_ROOT / LOG_LEVEL from the environment or .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    lake_root: Path = Path("./data")
    log_level: str = "INFO"
    config_dir: Path = Path("configs/datasets")
    contract_dir: Path = Path("data_contracts")
    crosswalk_config: Path = Path("configs/crosswalks/county_aliases.yaml")


def get_settings() -> Settings:
    return Settings()
