"""HM Land Registry Price Paid Data: every residential sale in England and Wales since 1995.

One CSV of about 5.5 GB with no header row. Each monthly release is the whole
history, and recent months keep filling in, so the table is replaced in full.
"""

from __future__ import annotations

from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.sources import http

URL = "http://prod2.publicdata.landregistry.gov.uk.s3-website-eu-west-1.amazonaws.com/pp-complete.csv"
TABLE = "price_paid"

# Columns in file order. The date arrives as "2025-03-21 00:00" and is parsed in dbt.
SCHEMA: Schema = [
    ("transaction_id", "STRING"),
    ("price", "INT64"),
    ("date_of_transfer", "STRING"),
    ("postcode", "STRING"),
    ("property_type", "STRING"),
    ("old_new", "STRING"),
    ("duration", "STRING"),
    ("paon", "STRING"),
    ("saon", "STRING"),
    ("street", "STRING"),
    ("locality", "STRING"),
    ("town_city", "STRING"),
    ("district", "STRING"),
    ("county", "STRING"),
    ("ppd_category_type", "STRING"),
    ("record_status", "STRING"),
]


def edition() -> str:
    """The date the publisher last replaced the file, such as 2026-10-28."""
    response = requests.head(URL, timeout=http.TIMEOUT, allow_redirects=True)
    response.raise_for_status()
    return parsedate_to_datetime(response.headers["Last-Modified"]).date().isoformat()


def load(client, workdir: Path) -> dict[str, int]:
    file = http.download(URL, workdir / "pp-complete.csv")
    return {TABLE: replace_table(client, TABLE, file, SCHEMA)}
