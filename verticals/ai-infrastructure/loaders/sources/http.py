"""Shared download helper."""

from __future__ import annotations

import time
from pathlib import Path

import requests

TIMEOUT = 120
ATTEMPTS = 4  # tries for a server error (5xx), a dropped connection or a timeout
RETRY_PAUSE = 2.0  # seconds before the second try; doubles each time

# Some publishers (the ONS among them) reject the default python-requests User-Agent.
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


def get_json(url: str, *, pause: float = 0.0) -> dict:
    """GET `url` and return the parsed JSON body; raises on any non-200 status.

    `pause` sleeps first, for publishers that rate limit (ONS wants 3 seconds between calls).
    """
    if pause:
        time.sleep(pause)
    response = requests.get(url, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def get(url: str, *, attempts: int = ATTEMPTS, timeout: float = TIMEOUT) -> requests.Response:
    """GET `url` with browser headers, retrying server errors (5xx), dropped connections and timeouts.

    Any other error status (a 404, say) raises at once. After the last try the last error is raised.
    """
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, headers=BROWSER_HEADERS, timeout=timeout)
            if response.status_code < 500:
                response.raise_for_status()
                return response
            error: Exception = requests.HTTPError(f"{response.status_code} Server Error for url: {url}", response=response)
        except (requests.ConnectionError, requests.Timeout) as failure:
            error = failure
        if attempt == attempts:
            raise error
        time.sleep(RETRY_PAUSE * 2 ** (attempt - 1))
    raise AssertionError("unreachable")
