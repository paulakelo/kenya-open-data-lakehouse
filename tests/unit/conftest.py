import httpx
import pytest
from tenacity import wait_none

from kenya_lakehouse.ingestion import worldbank
from kenya_lakehouse.ingestion.config import DatasetConfig


@pytest.fixture(autouse=True)
def no_retry_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worldbank._get.retry, "wait", wait_none())


@pytest.fixture
def cfg() -> DatasetConfig:
    return DatasetConfig(
        name="worldbank_population",
        source="worldbank",
        kind="http_json_paginated",
        url="https://api.worldbank.org/v2/country/KE/indicator/{indicator}",
        indicators=["SP.POP.TOTL"],
        params={"format": "json", "per_page": 100},
        license="CC BY 4.0",
        attribution="The World Bank: test",
    )


def make_payload(page: int, pages: int, value: float = 1.0) -> list:  # type: ignore[type-arg]
    head = {"page": page, "pages": pages, "per_page": 100, "total": pages}
    return [head, [{"date": str(2000 + page), "value": value}]]


def paged_handler(pages: int, value: float = 1.0):  # type: ignore[no-untyped-def]
    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        return httpx.Response(200, json=make_payload(page, pages, value))

    return handler
