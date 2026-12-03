"""Finding the newest monthly file on the HM Land Registry UK House Price Index server.

The full file and the repossession file sit side by side, each named for a month token
(`UK-HPI-full-file-2026-09.csv`, `Repossession-2026-09.csv`). A month that is not published yet
returns 404 with an XML body, so the newest file is found by probing back from today.
"""

from __future__ import annotations

from datetime import date

import requests

from loaders.sources import http

LOOKBACK_MONTHS = 6


def months_back(today: date, count: int) -> list[str]:
    """`count` month tokens (YYYY-MM), starting with the month of `today` and going back."""
    months = []
    year, month = today.year, today.month
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return months


def newest_month(url_template: str, today: date, *, what: str) -> str:
    """The newest month (YYYY-MM) whose file exists at `url_template` (which holds `{month}`).

    Only 404 means "not published yet". Any other status raises, because falling back would load an
    older file over a newer one. `what` names the file in messages.
    """
    for month in months_back(today, LOOKBACK_MONTHS):
        status = requests.head(url_template.format(month=month), timeout=http.TIMEOUT, allow_redirects=True).status_code
        if status == 200:
            return month
        if status != 404:
            raise IOError(f"{what} file for {month} returned HTTP {status}")
    raise LookupError(f"no {what} file found for the six months to {today:%Y-%m}; the file may have moved")
