"""Shared download helper."""

from __future__ import annotations

import time
from email.utils import parsedate_to_datetime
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


def get_json(url: str, *, pause: float = 0.0) -> dict:
    """GET `url` and return the parsed JSON body; raises on any non-200 status.

    `pause` sleeps first, for publishers that rate limit (ONS wants 3 seconds between calls).
    """
    if pause:
        time.sleep(pause)
    response = requests.get(url, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def get_text(url: str, *, headers: dict | None = None) -> str:
    """GET `url` and return the body as text; raises on any non-200 status. `headers` add to the browser ones."""
    response = requests.get(url, headers={**BROWSER_HEADERS, **(headers or {})}, timeout=TIMEOUT)
    response.raise_for_status()
    return response.text


def final_url(url: str) -> str:
    """Where a GET of `url` ends up after redirects; the body is not read."""
    with requests.get(url, headers=BROWSER_HEADERS, timeout=TIMEOUT, stream=True, allow_redirects=True) as response:
        response.raise_for_status()
        return response.url


def last_modified(url: str) -> str | None:
    """The `Last-Modified` date of `url` as YYYY-MM-DD (UTC), or None when the server sends none."""
    response = requests.head(url, headers=BROWSER_HEADERS, timeout=TIMEOUT, allow_redirects=True)
    response.raise_for_status()
    stamp = response.headers.get("Last-Modified")
    return parsedate_to_datetime(stamp).date().isoformat() if stamp else None
