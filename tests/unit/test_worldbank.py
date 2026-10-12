import httpx
import pytest
import respx

from kenya_lakehouse.ingestion.worldbank import WorldBankError, fetch_indicator

from .conftest import make_payload, paged_handler

URL = "https://api.worldbank.org/v2/country/KE/indicator/SP.POP.TOTL"


@respx.mock
def test_pagination_yields_one_file_per_page(cfg):  # type: ignore[no-untyped-def]
    respx.get(URL).mock(side_effect=paged_handler(3))
    with httpx.Client() as client:
        files = fetch_indicator(client, cfg, "SP.POP.TOTL")
    assert [f.filename for f in files] == [
        "SP.POP.TOTL.page001.json",
        "SP.POP.TOTL.page002.json",
        "SP.POP.TOTL.page003.json",
    ]


@respx.mock
def test_retries_on_503_then_succeeds(cfg):  # type: ignore[no-untyped-def]
    route = respx.get(URL).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=make_payload(1, 1))]
    )
    with httpx.Client() as client:
        files = fetch_indicator(client, cfg, "SP.POP.TOTL")
    assert len(files) == 1 and route.call_count == 2


@respx.mock
def test_404_fails_fast(cfg):  # type: ignore[no-untyped-def]
    route = respx.get(URL).mock(return_value=httpx.Response(404))
    with httpx.Client() as client, pytest.raises(httpx.HTTPStatusError):
        fetch_indicator(client, cfg, "SP.POP.TOTL")
    assert route.call_count == 1


@respx.mock
def test_http_200_error_body_raises(cfg):  # type: ignore[no-untyped-def]
    body = [{"message": [{"id": "120", "key": "Invalid value", "value": "bad"}]}]
    respx.get(URL).mock(return_value=httpx.Response(200, json=body))
    with httpx.Client() as client, pytest.raises(WorldBankError):
        fetch_indicator(client, cfg, "SP.POP.TOTL")
