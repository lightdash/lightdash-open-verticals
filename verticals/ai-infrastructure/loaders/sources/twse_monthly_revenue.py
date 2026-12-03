"""Monthly revenue of TSMC and Taiwan's AI server makers from January 2015, from the Taiwan Stock Exchange.

Every company listed in Taiwan reports its revenue for each month by the tenth of the next, and the Taiwan Stock
Exchange publishes them together as the "monthly revenue summary of listed companies" (上市公司每月營業收入彙總表).
The newest month is on the exchange's open data API (`openapi.twse.com.tw/v1/opendata/t187ap05_L`). Earlier months
are on the same table's archive pages on the exchange's Market Observation Post System
(`mopsov.twse.com.tw/nas/t21/sii/t21sc03_{year}_{month}_0.html`, one page per month with the year in the Taiwan
calendar, 2026 being 115). Figures are in thousands of New Taiwan dollars.

This loader keeps the companies in `COMPANIES`: TSMC, which makes almost every advanced AI chip, and the contract
manufacturers that build most AI servers (Foxconn, Quanta, Wistron, Wiwynn) and the largest chip packager (ASE).

Raw columns: `month, company_code, company, revenue_thousand_twd`. One row per month and company. A company that
listed after January 2015 (Wiwynn in 2019) starts at its first month.

Edition: the newest month on the open data API, as `YYYY-MM`. Companies may restate a month, so every month is
reloaded.

Each archive page is retried on server errors and timeouts (`loaders.sources.http.get`), since the server sometimes answers 502.

Guards: TSMC must have every month from January 2015 to the newest, every revenue figure must be a whole number of
thousands, and no company may appear twice in a month.

Licence: Open Government Data License, version 1.0 (政府資料開放授權條款-第1版), as data.gov.tw lists the dataset;
it is compatible with CC BY 4.0. Cite the Taiwan Stock Exchange.
"""

from __future__ import annotations

import csv
import re
import time
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods, check_unique
from loaders.sources.http import get

API = "https://openapi.twse.com.tw/v1/opendata/t187ap05_L"
PAGE = "https://mopsov.twse.com.tw/nas/t21/sii/t21sc03_{roc_year}_{month}_0.html"
TABLE = "twse_monthly_revenue"
SCHEMA: Schema = [("month", "DATE"), ("company_code", "STRING"), ("company", "STRING"), ("revenue_thousand_twd", "INT64")]
# stock code: name in English
COMPANIES = {
    "2330": "TSMC", "2317": "Foxconn (Hon Hai)", "2382": "Quanta", "3231": "Wistron", "6669": "Wiwynn",
    "3711": "ASE",
}
REQUIRED = "2330"
FIRST_MONTH = (2015, 1)
PAUSE = 0.5
ROW = re.compile(r"<tr[^>]*>\s*<td[^>]*>\s*(\d{4})\s*</td>(.*?)</tr>", re.S | re.I)
CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S | re.I)


def roc_year(year: int) -> int:
    """2026 is year 115 in the Taiwan (Minguo) calendar."""
    return year - 1911


def parse_page(html: str, year: int, month: int) -> list[list]:
    """Raw rows for the companies in `COMPANIES` from one month's archive page."""
    out = []
    for code, rest in ROW.findall(html):
        if code not in COMPANIES:
            continue
        cells = CELL.findall(rest)
        if len(cells) < 2:
            raise ValueError(f"{year}-{month:02d} {code}: the row has {len(cells)} cells")
        revenue = cells[1].strip().replace(",", "")  # cells[0] is the name, cells[1] this month's revenue
        if not re.fullmatch(r"-?\d+", revenue):
            raise ValueError(f"{year}-{month:02d} {code}: revenue {revenue!r} is not a whole number")
        out.append([f"{year}-{month:02d}-01", code, COMPANIES[code], int(revenue)])
    return out


def newest_month() -> tuple[int, int]:
    """The month of TSMC's latest figure on the open data API. `資料年月` is the Taiwan year and month, e.g. 11510."""
    row = next((r for r in get(API).json() if r.get("公司代號") == REQUIRED), None)
    if row is None:
        raise ValueError("TSMC is not on the open data API")
    label = str(row["資料年月"])
    return int(label[:-2]) + 1911, int(label[-2:])


def months_until(newest: tuple[int, int]) -> list[tuple[int, int]]:
    out, (year, month) = [], FIRST_MONTH
    while (year, month) <= newest:
        out.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def check_tsmc(rows: list[list]) -> None:
    numbers = sorted(int(r[0][:4]) * 12 + int(r[0][5:7]) - 1 for r in rows if r[1] == REQUIRED)
    if not numbers:
        raise ValueError("no TSMC rows")
    check_periods(numbers, noun="month", show=lambda n: f"{n // 12}-{n % 12 + 1:02d}",
                  first=FIRST_MONTH[0] * 12 + FIRST_MONTH[1] - 1)


def _page(year: int, month: int) -> str:
    """One month's archive page. The server sometimes answers 502, so `get` retries."""
    return get(PAGE.format(roc_year=roc_year(year), month=month)).content.decode("cp950", errors="replace")


def edition() -> str:
    year, month = newest_month()
    return f"{year}-{month:02d}"


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    rows = []
    for year, month in months_until(newest_month()):
        rows += parse_page(_page(year, month), year, month)
        time.sleep(PAUSE)
    check_unique(rows, key=(0, 1), label="month, company")
    check_tsmc(rows)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
