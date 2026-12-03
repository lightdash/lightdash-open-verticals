"""Every company Y Combinator has funded and launched, from the community-maintained yc-oss API.

yc-oss (https://github.com/yc-oss/api) rebuilds a JSON copy of YC's public company directory every day from the
search index behind https://www.ycombinator.com/companies. It holds only companies with a public page on YC's
site, so companies that never launched publicly are missing. YC publishes no API of its own.

One row per company. Lists (former names, industries, tags, regions) are joined with " | " so the models can
split them. `launched_at` is when the company's page went up on YC's site, not when the company started.

Edition: the last-updated time in yc-oss's meta.json, so a load happens once a day at most.

Guards: at least `MINIMUM_ROWS` companies, no id twice, every company has a name and a batch, every number parses.

Licence: none stated. The directory is YC's; it is used here for a non-commercial showcase with attribution.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique

# GitHub's raw host is far faster than the GitHub Pages copy at yc-oss.github.io.
URL = "https://raw.githubusercontent.com/yc-oss/api/main/companies/all.json"
META_URL = "https://raw.githubusercontent.com/yc-oss/api/main/meta.json"
TABLE = "yc_companies"
SCHEMA: Schema = [
    ("id", "INT64"), ("name", "STRING"), ("slug", "STRING"), ("former_names", "STRING"), ("website", "STRING"),
    ("all_locations", "STRING"), ("one_liner", "STRING"), ("long_description", "STRING"), ("team_size", "INT64"),
    ("industry", "STRING"), ("subindustry", "STRING"), ("industries", "STRING"), ("tags", "STRING"),
    ("regions", "STRING"), ("launched_at", "TIMESTAMP"), ("top_company", "BOOL"), ("is_hiring", "BOOL"),
    ("nonprofit", "BOOL"), ("batch", "STRING"), ("status", "STRING"), ("stage", "STRING"), ("url", "STRING"),
]
LISTS = {"former_names", "industries", "tags", "regions"}
FLAGS = {"top_company": "top_company", "is_hiring": "isHiring", "nonprofit": "nonprofit"}
MINIMUM_ROWS = 5000
TIMEOUT = 120
SEPARATOR = " | "


def _text(value) -> str:
    return "" if value is None else str(value).strip()


def parse(companies: list[dict]) -> list[list[str]]:
    rows = []
    for company in companies:
        name = _text(company.get("name"))
        where = f"company {company.get('id')} ({name})"
        if not name:
            raise ValueError(f"{where}: no name")
        if not _text(company.get("batch")):
            raise ValueError(f"{where}: no batch")
        values = []
        for column, _ in SCHEMA:
            if column in LISTS:
                values.append(SEPARATOR.join(_text(v) for v in company.get(column) or [] if _text(v)))
            elif column in FLAGS:
                values.append("true" if company.get(FLAGS[column]) else "false")
            elif column in ("id", "team_size"):
                value = company.get(column)
                if value not in (None, "") and not isinstance(value, int):
                    raise ValueError(f"{where}: {column} {value!r} is not a whole number")
                values.append(_text(value))
            elif column == "launched_at":
                value = company.get(column)
                values.append(datetime.fromtimestamp(value, timezone.utc).isoformat() if value else "")
            else:
                values.append(_text(company.get(column)))
        rows.append(values)
    return rows


def _get_json(url: str):
    response = requests.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def edition() -> str:
    return _text(_get_json(META_URL).get("last_updated"))


def load(client, workdir: Path) -> dict[str, int]:
    rows = parse(_get_json(URL))
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"only {len(rows)} companies, expected at least {MINIMUM_ROWS}; the file looks truncated")
    check_unique(rows, key=(0,), label="company id")
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}


if __name__ == "__main__":  # quick look without BigQuery
    print(json.dumps(parse(_get_json(URL))[:2], indent=1))
