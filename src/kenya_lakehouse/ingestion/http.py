from dataclasses import dataclass

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential


@dataclass(frozen=True)
class FetchedFile:
    filename: str
    url: str
    params: dict[str, str | int]
    status_code: int | None
    content: bytes  # exact bytes from the wire; never re-serialized


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return code >= 500 or code == 429
    return False


@retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, max=20),
    reraise=True,
)
def get_with_retry(client: httpx.Client, url: str, params: dict[str, str | int]) -> httpx.Response:
    response = client.get(url, params=params)
    response.raise_for_status()
    return response
