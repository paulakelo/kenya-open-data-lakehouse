from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Reads LAKE_ROOT / LOG_LEVEL / DB URLs from the environment or .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    lake_root: Path = Path("./data")
    lake_uri: str = "./data"
    log_level: str = "INFO"
    config_dir: Path = Path("configs/datasets")
    contract_dir: Path = Path("data_contracts")
    crosswalk_config: Path = Path("configs/crosswalks/county_aliases.yaml")

    database_url: str | None = None
    loader_database_url: str | None = None
    reader_database_url: str | None = None


def get_settings() -> Settings:
    return Settings()
