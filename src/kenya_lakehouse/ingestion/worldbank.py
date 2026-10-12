import json
import logging

import httpx

from kenya_lakehouse.ingestion.config import WorldBankConfig
from kenya_lakehouse.ingestion.http import FetchedFile, get_with_retry

log = logging.getLogger(__name__)


class WorldBankError(Exception):
    """The API answered, but not with usable data."""


def _check_payload(content: bytes) -> tuple[int, int]:
    """Validate a response body; return (page, total_pages).

    The World Bank reports many errors as HTTP 200 with a body like
    [{"message": [{"id": "120", ...}]}], so the status code alone proves nothing.
    """
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as exc:
        raise WorldBankError("Response is not valid JSON") from exc
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], dict):
        raise WorldBankError("Unexpected payload shape")
    head = payload[0]
    if "message" in head:
        raise WorldBankError(f"API error: {head['message']}")
    if len(payload) < 2 or payload[1] is None:
        raise WorldBankError("Response contains no data rows")
    return int(head["page"]), int(head["pages"])


def fetch_indicator(
    client: httpx.Client, cfg: WorldBankConfig, indicator: str
) -> list[FetchedFile]:
    url = cfg.url.format(indicator=indicator)
    files: list[FetchedFile] = []
    page, pages = 1, 1
    while page <= pages:
        params = {**cfg.params, "page": page}
        response = get_with_retry(client, url, params)
        _, pages = _check_payload(response.content)
        files.append(
            FetchedFile(
                filename=f"{indicator}.page{page:03d}.json",
                url=str(response.request.url),
                params=params,
                status_code=response.status_code,
                content=response.content,
            )
        )
        log.info("fetched %s page %d/%d", indicator, page, pages)
        page += 1
    return files


def fetch_all(client: httpx.Client, cfg: WorldBankConfig) -> list[FetchedFile]:
    files: list[FetchedFile] = []
    for indicator in cfg.indicators:
        files.extend(fetch_indicator(client, cfg, indicator))
    return files
