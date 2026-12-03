"""Shared download helper."""

from __future__ import annotations

import time
from pathlib import Path

import requests

TIMEOUT = 120

# Some publishers (HM Land Registry, the Bank of England) reject the default python-requests User-Agent.
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-GB,en;q=0.9",
}


def download(url: str, target: Path, **kwargs) -> Path:
    """Stream `url` to `target` without holding the file in memory.

    Raises if fewer bytes arrive than the server said it would send. The server's count is of the bytes on the
    wire, which for a compressed response is smaller than the file written, so the comparison is with the bytes
    received, not the bytes written.
    """
    with requests.get(url, stream=True, timeout=TIMEOUT, **kwargs) as response:
        response.raise_for_status()
        expected = response.headers.get("Content-Length")
        with target.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=8 * 1024 * 1024):
                handle.write(chunk)
        received = response.raw.tell()
    if expected is not None and received != int(expected):
        raise IOError(f"download of {url} was cut short: got {received} of {expected} bytes")
    return target


RETRIES = 4
BACKOFF = 5.0


def get_with_retry(url: str, *, retries: int = RETRIES, backoff: float = BACKOFF, **kwargs) -> requests.Response:
    """GET `url`, retrying timeouts, dropped connections and 5xx answers with a growing pause (5, 10, 20 seconds).

    Some publishers' hosts are slow or briefly unavailable; a weekly run should not fail on one bad minute. A 4xx
    answer is not retried, and the last failure is raised as it came.
    """
    kwargs.setdefault("timeout", TIMEOUT)
    for attempt in range(retries):
        try:
            response = requests.get(url, **kwargs)
            if response.status_code < 500:
                response.raise_for_status()
                return response
            response.raise_for_status()
        except (requests.Timeout, requests.ConnectionError, requests.HTTPError) as error:
            transient = not isinstance(error, requests.HTTPError) or error.response is None or error.response.status_code >= 500
            if not transient or attempt == retries - 1:
                raise
            time.sleep(backoff * 2**attempt)
    raise AssertionError("unreachable")


def get_json(url: str, *, pause: float = 0.0) -> dict:
    """GET `url` and return the parsed JSON body; raises on any non-200 status.

    `pause` sleeps first, for publishers that rate limit (ONS wants 3 seconds between calls).
    """
    if pause:
        time.sleep(pause)
    return get_with_retry(url, headers=BROWSER_HEADERS).json()
