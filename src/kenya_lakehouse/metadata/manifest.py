import subprocess
from datetime import datetime
from importlib.metadata import version
from typing import Literal

from pydantic import BaseModel


class FileRecord(BaseModel):
    filename: str
    url: str
    params: dict[str, str | int]
    status_code: int | None
    bytes: int
    sha256: str


class Manifest(BaseModel):
    dataset: str
    source: str
    retrieved_at: datetime
    pipeline_version: str
    git_sha: str | None
    license: str
    attribution: str
    acquisition: Literal["http", "manual"] = "http"
    content_fingerprint: str  # hash over all file hashes: "did anything change?"
    files: list[FileRecord]


class BronzeManifest(BaseModel):
    dataset: str
    raw_run: str
    contract_version: int
    row_count: int
    columns: dict[str, str]  # column name -> arrow type, for schema-drift diffs
    parquet_sha256: str
    pipeline_version: str
    git_sha: str | None
    built_at: datetime
    national_total: int | None = None
    edition: str | None = None
    units: str | None = None
    price_basis: str | None = None
    national_totals: dict[str, int] | None = None


def pipeline_version() -> str:
    return version("kenya-lakehouse")


def current_git_sha() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        )
        return out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None  # not a git checkout (e.g. installed package); that's fine
