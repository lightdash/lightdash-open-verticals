"""Capital spending and revenue of the companies building and supplying AI data centres, from SEC filings.

The SEC's company facts API (`data.sec.gov/api/xbrl/companyfacts`) returns every figure a company has tagged in its
10-Q and 10-K filings. This loader keeps two measures for each company in `COMPANIES`:

- capital spending: cash paid for property and equipment, tagged `PaymentsToAcquirePropertyPlantAndEquipment` or
  `PaymentsToAcquireProductiveAssets`. It leaves out equipment taken on finance leases, which some companies report
  as a separate line.
- revenue: `RevenueFromContractWithCustomerExcludingAssessedTax`, `Revenues` or, before 2018, `SalesRevenueNet`.

Companies change tags over the years, so each measure lists its tags in order of preference (`tag_rank`, 1 first).

Raw columns: `ticker, company, measure, tag, tag_rank, period_start, period_end, value_usd, form, filed, accession,
fiscal_year, fiscal_period`. One row per figure as filed: the same period appears in several filings, and cash flow
figures are year to date, so the models pick one figure per period and turn year-to-date totals into quarters.

Edition: the date of the newest filing across all the companies.

Guards: every company must have figures for both measures, every value must be a whole number of dollars, and no
filing may repeat a figure for the same tag and period.

The SEC asks automated clients to name themselves and to stay under ten requests a second; this loader sends a plain
client name and pauses between companies.

Licence: SEC filings are public records and EDGAR data is free to reuse.
"""

from __future__ import annotations

import csv
import time
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique

URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
HEADERS = {"User-Agent": "lightdash-demo-ai-infrastructure loader", "Accept": "application/json"}
TABLE = "sec_financials"
SCHEMA: Schema = [
    ("ticker", "STRING"), ("company", "STRING"), ("measure", "STRING"), ("tag", "STRING"), ("tag_rank", "INT64"),
    ("period_start", "DATE"), ("period_end", "DATE"), ("value_usd", "INT64"), ("form", "STRING"), ("filed", "DATE"),
    ("accession", "STRING"), ("fiscal_year", "INT64"), ("fiscal_period", "STRING"),
]
# ticker, SEC central index key, name
COMPANIES = (
    ("MSFT", 789019, "Microsoft"), ("GOOGL", 1652044, "Alphabet"), ("AMZN", 1018724, "Amazon"),
    ("META", 1326801, "Meta"), ("ORCL", 1341439, "Oracle"), ("CRWV", 1769628, "CoreWeave"),
    ("NVDA", 1045810, "Nvidia"), ("AMD", 2488, "AMD"), ("AVGO", 1730168, "Broadcom"),
)
MEASURES = {
    "capital_spending": ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"),
    "revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"),
}
FORMS = {"10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT"}
TIMEOUT = 60
PAUSE = 0.3


def parse(ticker: str, company: str, payload: dict) -> list[list]:
    """Raw rows for one company: every 10-Q and 10-K figure with a start date for the tags in `MEASURES`."""
    tags = payload.get("facts", {}).get("us-gaap", {})
    out = []
    for measure, names in MEASURES.items():
        for rank, tag in enumerate(names, 1):
            for fact in tags.get(tag, {}).get("units", {}).get("USD", []):
                if fact.get("form") not in FORMS or "start" not in fact:
                    continue
                value = fact["val"]
                if isinstance(value, float) and value.is_integer():
                    value = int(value)
                if not isinstance(value, int):
                    raise ValueError(f"{ticker} {tag} {fact['start']} to {fact['end']}: {value!r} is not whole dollars")
                out.append([ticker, company, measure, tag, rank, fact["start"], fact["end"], value, fact["form"],
                            fact["filed"], fact["accn"], fact.get("fy") or "", fact.get("fp") or ""])
    return out


def check_companies(rows: list[list]) -> None:
    found = {(r[0], r[2]) for r in rows}
    missing = [f"{t} {m}" for t, _, _ in COMPANIES for m in MEASURES if (t, m) not in found]
    if missing:
        raise ValueError(f"no figures for: {', '.join(missing)}")


def _fetch(cik: int) -> dict:
    response = requests.get(URL.format(cik=cik), headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def _rows() -> list[list]:
    rows = []
    for ticker, cik, company in COMPANIES:
        rows += parse(ticker, company, _fetch(cik))
        time.sleep(PAUSE)
    return rows


def edition() -> str:
    return max(r[9] for r in _rows())


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    rows = _rows()
    check_companies(rows)
    check_unique(rows, key=(0, 3, 5, 6, 10), label="ticker, tag, period, filing")
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
