"""US federal contract spending on consulting, from USAspending.gov.

Three tables, all contract awards only (award types A to D: purchase orders, delivery orders, definitive contracts,
BPA calls), for the four consulting industries by the NAICS code on the contract, from fiscal year 2008 (the API's
earliest) to now:

- `usaspending_months`: obligations by industry and month (`spending_over_time`).
- `usaspending_recipients`: the 100 largest recipients by obligations for each industry and fiscal year
  (`spending_by_category/recipient`).
- `usaspending_agencies`: obligations by awarding agency for each industry and fiscal year
  (`spending_by_category/awarding_agency`).

Obligations are the amounts the government committed in the period; corrections and de-obligations can make a month
negative. The contracting officer picks the NAICS code, so a few recipients sit oddly in an industry.

Edition: `/awards/last_updated/`, the date USAspending last refreshed its data (daily).

Licence: US government work, public domain. Source: USAspending.gov, US Department of the Treasury.
"""

from __future__ import annotations

import csv
import datetime as dt
import time
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique

API = "https://api.usaspending.gov/api/v2"
INDUSTRIES = ("5412", "5413", "5415", "5416")
AWARD_TYPES = ["A", "B", "C", "D"]
FIRST_FY = 2008
TOP_RECIPIENTS = 100
TIMEOUT = 120
PAUSE = 0.2

MONTHS_SCHEMA: Schema = [("naics", "STRING"), ("month", "DATE"), ("fiscal_year", "INT64"),
                         ("obligations_usd", "FLOAT64")]
RECIPIENTS_SCHEMA: Schema = [("naics", "STRING"), ("fiscal_year", "INT64"), ("rank", "INT64"),
                             ("recipient_name", "STRING"), ("recipient_uei", "STRING"),
                             ("recipient_id", "STRING"), ("obligations_usd", "FLOAT64")]
AGENCIES_SCHEMA: Schema = [("naics", "STRING"), ("fiscal_year", "INT64"), ("agency_name", "STRING"),
                           ("agency_code", "STRING"), ("obligations_usd", "FLOAT64")]


def _post(path: str, body: dict, attempts: int = 4) -> dict:
    for attempt in range(attempts):
        response = requests.post(f"{API}/{path}", json=body, timeout=TIMEOUT)
        if response.status_code < 500 and response.status_code != 429:
            response.raise_for_status()
            return response.json()
        time.sleep(5 * (attempt + 1))
    response.raise_for_status()
    return response.json()


def _filters(naics: str, start: str, end: str) -> dict:
    return {"naics_codes": {"require": [naics]}, "award_type_codes": AWARD_TYPES,
            "time_period": [{"start_date": start, "end_date": end}]}


def current_fiscal_year(today: dt.date | None = None) -> int:
    today = today or dt.date.today()
    return today.year + (1 if today.month >= 10 else 0)


def fiscal_month_to_date(fiscal_year: int, fiscal_month: int) -> str:
    """Fiscal month 1 is October of the year before the fiscal year."""
    year = fiscal_year - 1 if fiscal_month <= 3 else fiscal_year
    month = (fiscal_month + 8) % 12 + 1
    return f"{year}-{month:02d}-01"


def parse_months(naics: str, payload: dict, today: dt.date | None = None) -> list[list]:
    """Monthly rows up to the current month (the API pads the fiscal year with empty future months)."""
    limit = (today or dt.date.today()).strftime("%Y-%m-01")
    out = []
    for r in payload["results"]:
        fy, fm = int(r["time_period"]["fiscal_year"]), int(r["time_period"]["month"])
        month = fiscal_month_to_date(fy, fm)
        if month <= limit:
            out.append([naics, month, fy, round(float(r["aggregated_amount"] or 0), 2)])
    return out


def fetch_months() -> list[list]:
    rows = []
    for naics in INDUSTRIES:
        body = {"group": "month", "filters": _filters(naics, "2007-10-01", dt.date.today().isoformat())}
        rows += parse_months(naics, _post("search/spending_over_time/", body))
        time.sleep(PAUSE)
    return rows


def fetch_by_category(category: str, naics: str, fy: int, limit: int) -> list[dict]:
    body = {"limit": limit, "page": 1, "filters": _filters(naics, f"{fy - 1}-10-01", f"{fy}-09-30")}
    return _post(f"search/spending_by_category/{category}/", body)["results"]


def fetch_recipients() -> list[list]:
    rows = []
    for naics in INDUSTRIES:
        for fy in range(FIRST_FY, current_fiscal_year() + 1):
            for rank, r in enumerate(fetch_by_category("recipient", naics, fy, TOP_RECIPIENTS), 1):
                rows.append([naics, fy, rank, (r.get("name") or "").strip(), r.get("uei") or "",
                             r.get("recipient_id") or "", round(float(r["amount"] or 0), 2)])
            time.sleep(PAUSE)
    return rows


def fetch_agencies() -> list[list]:
    rows = []
    for naics in INDUSTRIES:
        for fy in range(FIRST_FY, current_fiscal_year() + 1):
            for r in fetch_by_category("awarding_agency", naics, fy, 100):
                rows.append([naics, fy, (r.get("name") or "").strip(), r.get("code") or "",
                             round(float(r["amount"] or 0), 2)])
            time.sleep(PAUSE)
    return rows


def check_months(rows: list[list]) -> None:
    for naics in INDUSTRIES:
        n = sum(1 for r in rows if r[0] == naics)
        if n < 12 * 17:
            raise ValueError(f"NAICS {naics}: only {n} months of obligations, expected at least 204")


def _write(rows: list[list], path: Path) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return path


def edition() -> str:
    response = requests.get(f"{API}/awards/last_updated/", timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()["last_updated"]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    months = fetch_months()
    check_months(months)
    check_unique(months, key=(0, 1), label="naics, month")
    recipients = fetch_recipients()
    check_unique(recipients, key=(0, 1, 5), label="naics, fiscal year, recipient")
    agencies = fetch_agencies()
    check_unique(agencies, key=(0, 1, 2), label="naics, fiscal year, agency")
    return {
        "usaspending_months": replace_table(client, "usaspending_months",
                                            _write(months, workdir / "months.csv"), MONTHS_SCHEMA),
        "usaspending_recipients": replace_table(client, "usaspending_recipients",
                                                _write(recipients, workdir / "recipients.csv"), RECIPIENTS_SCHEMA),
        "usaspending_agencies": replace_table(client, "usaspending_agencies",
                                              _write(agencies, workdir / "agencies.csv"), AGENCIES_SCHEMA),
    }
