import json
import logging
from typing import Any

import httpx

from kenya_lakehouse.ingestion.config import GeoBoundariesConfig
from kenya_lakehouse.ingestion.http import FetchedFile, get_with_retry

log = logging.getLogger(__name__)

REQUIRED_META_KEYS = ("boundaryID", "boundaryISO", "boundaryType", "gjDownloadURL")


class GeoBoundariesError(Exception):
    """The API or download answered, but not with what we asked for."""


def _check_metadata(content: bytes, cfg: GeoBoundariesConfig) -> dict[str, Any]:
    try:
        meta = json.loads(content)
    except json.JSONDecodeError as exc:
        raise GeoBoundariesError("metadata response is not valid JSON") from exc
    if not isinstance(meta, dict):
        raise GeoBoundariesError(f"metadata is a {type(meta).__name__}, expected an object")
    missing = [k for k in REQUIRED_META_KEYS if k not in meta]
    if missing:
        raise GeoBoundariesError(f"metadata missing keys {missing} (API changed?)")
    if meta["boundaryISO"] != cfg.iso3 or meta["boundaryType"] != cfg.adm_level:
        raise GeoBoundariesError(
            f"asked for {cfg.iso3}/{cfg.adm_level}, "
            f"got {meta['boundaryISO']}/{meta['boundaryType']}"
        )
    return meta


def _check_geojson(content: bytes) -> int:
    """Shape check only; real spatial validation is Milestone 4. Returns feature count."""
    try:
        gj = json.loads(content)  # also catches HTML error pages and Git LFS pointer files
    except json.JSONDecodeError as exc:
        raise GeoBoundariesError("download is not JSON (HTML error page? LFS pointer?)") from exc
    if not isinstance(gj, dict) or gj.get("type") != "FeatureCollection":
        raise GeoBoundariesError("download is not a GeoJSON FeatureCollection")
    features = gj.get("features")
    if not features:
        raise GeoBoundariesError("GeoJSON has no features")
    return len(features)


def fetch_all(client: httpx.Client, cfg: GeoBoundariesConfig) -> list[FetchedFile]:
    api_url = cfg.api_url.format(iso3=cfg.iso3, adm_level=cfg.adm_level)
    meta_resp = get_with_retry(client, api_url, {})
    meta = _check_metadata(meta_resp.content, cfg)

    geojson_url = str(meta["gjDownloadURL"])
    geo_resp = get_with_retry(client, geojson_url, {})
    count = _check_geojson(geo_resp.content)
    log.info("fetched %s %s: %d features", cfg.iso3, cfg.adm_level, count)

    return [
        FetchedFile("metadata.json", api_url, {}, meta_resp.status_code, meta_resp.content),
        FetchedFile(
            f"{cfg.iso3}-{cfg.adm_level}.geojson",
            geojson_url,  # the commit-pinned URL we requested, not the redirect target
            {},
            geo_resp.status_code,
            geo_resp.content,
        ),
    ]
