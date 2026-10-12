import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
import respx

from kenya_lakehouse.ingestion.geoboundaries import GeoBoundariesError, fetch_all
from kenya_lakehouse.ingestion.runner import run_ingestion

API = "https://www.geoboundaries.org/api/current/gbOpen/KEN/ADM1/"
GJ = "https://github.com/wmgeolab/geoBoundaries/raw/abc123/releaseData/gbOpen/KEN/ADM1/g.geojson"
GJ_FINAL = "https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/abc123/g.geojson"
T0 = datetime(2026, 10, 14, 9, 0, 0, tzinfo=UTC)


def meta(**over: Any) -> dict[str, Any]:
    base = {
        "boundaryID": "KEN-ADM1-1",
        "boundaryISO": "KEN",
        "boundaryType": "ADM1",
        "gjDownloadURL": GJ,
    }
    base.update(over)
    return base


def collection(n: int = 3) -> bytes:
    feats = [{"type": "Feature", "properties": {"i": i}, "geometry": None} for i in range(n)]
    return json.dumps({"type": "FeatureCollection", "features": feats}).encode()


@respx.mock
def test_returns_metadata_then_geojson_byte_exact(geo_cfg):  # type: ignore[no-untyped-def]
    body = collection()
    respx.get(API).mock(return_value=httpx.Response(200, json=meta()))
    respx.get(GJ).mock(return_value=httpx.Response(200, content=body))
    with httpx.Client() as client:
        files = fetch_all(client, geo_cfg)
    assert [f.filename for f in files] == ["metadata.json", "KEN-ADM1.geojson"]
    assert files[1].content == body and files[1].url == GJ


@respx.mock
def test_retries_503_on_download(geo_cfg):  # type: ignore[no-untyped-def]
    respx.get(API).mock(return_value=httpx.Response(200, json=meta()))
    route = respx.get(GJ).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, content=collection())]
    )
    with httpx.Client() as client:
        fetch_all(client, geo_cfg)
    assert route.call_count == 2


@pytest.mark.parametrize(
    "metadata",
    [meta(boundaryISO="UGA"), meta(boundaryType="ADM2"), {"boundaryID": "x"}, [meta()]],
)
@respx.mock
def test_bad_metadata_rejected(geo_cfg, metadata):  # type: ignore[no-untyped-def]
    respx.get(API).mock(return_value=httpx.Response(200, json=metadata))
    with httpx.Client() as client, pytest.raises(GeoBoundariesError):
        fetch_all(client, geo_cfg)


@pytest.mark.parametrize(
    "body",
    [
        b"<html>rate limited</html>",
        b"version https://git-lfs.github.com/spec/v1",
        b'{"type":"FeatureCollection","features":[]}',
    ],
)
@respx.mock
def test_bad_download_rejected(geo_cfg, body):  # type: ignore[no-untyped-def]
    respx.get(API).mock(return_value=httpx.Response(200, json=meta()))
    respx.get(GJ).mock(return_value=httpx.Response(200, content=body))
    with httpx.Client() as client, pytest.raises(GeoBoundariesError):
        fetch_all(client, geo_cfg)


@respx.mock
def test_runner_follows_redirects_and_is_idempotent(geo_cfg, tmp_path):  # type: ignore[no-untyped-def]
    respx.get(API).mock(return_value=httpx.Response(200, json=meta()))
    respx.get(GJ).mock(return_value=httpx.Response(302, headers={"location": GJ_FINAL}))
    respx.get(GJ_FINAL).mock(return_value=httpx.Response(200, content=collection()))
    first = run_ingestion(geo_cfg, tmp_path, now=T0)
    second = run_ingestion(geo_cfg, tmp_path, now=T0.replace(hour=10))
    assert first.status == "ingested" and second.status == "unchanged"
    assert (first.run_dir / "KEN-ADM1.geojson").read_bytes() == collection()
