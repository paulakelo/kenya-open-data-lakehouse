"""Store factory resolving LocalStore or S3Store based on LAKE_URI."""

import os
from pathlib import Path
from urllib.parse import urlparse

from kenya_lakehouse.storage.base import LakeStore
from kenya_lakehouse.storage.local import LocalStore
from kenya_lakehouse.storage.s3 import S3Store


def get_store(lake_uri: str | Path | None = None) -> LakeStore:
    """Resolve and instantiate a LakeStore from a URI or path string."""
    if lake_uri is None:
        lake_uri = os.getenv("LAKE_URI") or os.getenv("LAKE_ROOT") or "data"

    uri_str = str(lake_uri)

    if uri_str.startswith("s3://"):
        parsed = urlparse(uri_str)
        bucket = parsed.netloc
        prefix = parsed.path.lstrip("/")
        return S3Store(bucket=bucket, prefix=prefix)

    # Local file path
    if uri_str.startswith("file://"):
        uri_str = uri_str.removeprefix("file://")

    return LocalStore(Path(uri_str))
