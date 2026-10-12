import subprocess
from datetime import datetime
from importlib.metadata import version

from pydantic import BaseModel


class FileRecord(BaseModel):
    filename: str
    url: str
    params: dict[str, str | int]
    status_code: int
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
    content_fingerprint: str  # hash over all file hashes: "did anything change?"
    files: list[FileRecord]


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
