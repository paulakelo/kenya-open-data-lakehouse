import json
import logging
from dataclasses import dataclass

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from kenya_lakehouse.ingestion.config import DatasetConfig

log = logging.getLogger(__name__)


class WorldBankError(Exception):
    """The API answered, but not with usable data."""


@dataclass(frozen=True)
class FetchedFile:
    filename: str
    url: str
    params: dict[str, str | int]
    status_code: int
    content: bytes  # exact bytes from the wire; never re-serialized


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):  # timeouts, connection resets
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return code >= 500 or code == 429
    return False  # 4xx = our bug, fail immediately


@retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, max=20),
    reraise=True,
)
def _get(client: httpx.Client, url: str, params: dict[str, str | int]) -> httpx.Response:
    response = client.get(url, params=params)
    response.raise_for_status()
    return response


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
    client: httpx.Client, cfg: DatasetConfig, indicator: str
) -> list[FetchedFile]:
    url = cfg.url.format(indicator=indicator)
    files: list[FetchedFile] = []
    page, pages = 1, 1
    while page <= pages:
        params = {**cfg.params, "page": page}
        response = _get(client, url, params)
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


def fetch_all(client: httpx.Client, cfg: DatasetConfig) -> list[FetchedFile]:
    files: list[FetchedFile] = []
    for indicator in cfg.indicators:
        files.extend(fetch_indicator(client, cfg, indicator))
    return files
