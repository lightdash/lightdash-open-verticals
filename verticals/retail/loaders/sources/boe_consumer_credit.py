"""Consumer credit to UK households, monthly from March 1993, from the Bank of England Database.

The Bank's statistical database (the IADB) serves any set of its series as CSV. This loader asks for twelve: for
credit cards and for all consumer credit, the amount owed at the end of the month, the net new lending in the month
(new borrowing less repayments) and the gross new lending in the month, each seasonally adjusted and not seasonally
adjusted. All are sterling lending to individuals, in millions of pounds. "All consumer credit" is the Bank's total
excluding the Student Loans Company: credit cards, car finance, personal loans, overdrafts and the like, but not
student loans, whose payments to students would swamp the season. The models take credit cards from it to get the
other consumer credit.

| series | product | measure | adjustment |
|---|---|---|---|
| LPMVZRJ, LPMVZRE | credit cards | amount owed | seasonally adjusted, not adjusted |
| LPMVZQX, LPMVZQS | credit cards | net lending | seasonally adjusted, not adjusted |
| LPMVZQO, LPMVZQH | credit cards | gross lending | seasonally adjusted, not adjusted |
| LPMBI2O, LPMBI2P | all consumer credit, excluding student loans | amount owed | seasonally adjusted, not adjusted |
| LPMB3PS, LPMB3PT | all consumer credit, excluding student loans | net lending | seasonally adjusted, not adjusted |
| LPMB3PU, LPMB3PV | all consumer credit, excluding student loans | gross lending | seasonally adjusted, not adjusted |

The not adjusted series keep the December peak and the January repayments, which is the Christmas story; the adjusted
ones take the season out, which is how the Bank measures growth. The Bank revises recent months with each release, so
the whole series is reloaded each time.

Raw columns: `series_code, product, measure, adjustment, month_start, value_millions`. One row per series and month
the Bank has a figure for. The Bank dates each figure to the last day of the month; `month_start` is the first.

Edition: the newest month across the series.

Guards: every series must come back, each with at least `MINIMUM_MONTHS` months, every value must be a number, no
series may repeat a month, and the newest month must be within `STALE_AFTER_MONTHS` of today, so a stuck download
stops the load. The Bank publishes a month about four weeks after it ends.

Licence: the Bank of England's legal page says "Reproduction of data in the Database is subject to the terms of the
UK Open Government Licence" (https://www.bankofengland.co.uk/legal). The website terms that ask for permission apply to
the Bank's other material, not to the Database.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number
from loaders.sources.http import BROWSER_HEADERS, TIMEOUT

TABLE = "boe_consumer_credit"
SCHEMA: Schema = [("series_code", "STRING"), ("product", "STRING"), ("measure", "STRING"), ("adjustment", "STRING"),
                  ("month_start", "DATE"), ("value_millions", "FLOAT64")]
CARDS, ALL = "Credit cards", "All consumer credit"
OWED, NET, GROSS = "Amount owed", "Net lending", "Gross lending"
SA, NSA = "Seasonally adjusted", "Not seasonally adjusted"
SERIES = {
    "LPMVZRJ": (CARDS, OWED, SA), "LPMVZRE": (CARDS, OWED, NSA),
    "LPMVZQX": (CARDS, NET, SA), "LPMVZQS": (CARDS, NET, NSA),
    "LPMVZQO": (CARDS, GROSS, SA), "LPMVZQH": (CARDS, GROSS, NSA),
    "LPMBI2O": (ALL, OWED, SA), "LPMBI2P": (ALL, OWED, NSA),
    "LPMB3PS": (ALL, NET, SA), "LPMB3PT": (ALL, NET, NSA),
    "LPMB3PU": (ALL, GROSS, SA), "LPMB3PV": (ALL, GROSS, NSA),
}
URL = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/1993"
       "&Dateto=now&SeriesCodes={codes}&CSVF=CN&UsingCodes=Y&VPD=Y&VFD=N")
MINIMUM_MONTHS = 200
STALE_AFTER_MONTHS = 4


def parse(text: str, *, minimum_months: int = MINIMUM_MONTHS) -> list[list[str]]:
    """Long rows `[series_code, product, measure, adjustment, month_start, value_millions]` from the IADB's
    `DATE,SERIES,VALUE` CSV."""
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    header = next(reader, None)
    if header != ["DATE", "SERIES", "VALUE"]:
        raise ValueError(f"expected a DATE,SERIES,VALUE header, got {header!r}; the Bank may have sent an error page")
    rows, months = [], {code: 0 for code in SERIES}
    for line in reader:
        if not line or not line[0].strip():
            continue
        day, code, value = (cell.strip() for cell in line)
        if code not in SERIES:
            raise ValueError(f"unexpected series {code!r}")
        if value == "":
            continue
        month = datetime.strptime(day, "%d %b %Y").date().replace(day=1)
        rows.append([code, *SERIES[code], month.isoformat(), number(value, where=f"{code} {day}")])
        months[code] += 1
    short = [f"{code} ({n} months)" for code, n in months.items() if n < minimum_months]
    if short:
        raise ValueError(f"too few months for: {', '.join(short)}")
    check_unique(rows, key=(0, 4), label="series and month")
    return rows


def check_fresh(rows: list[list[str]], today: date, *, stale_after_months: int = STALE_AFTER_MONTHS) -> None:
    newest = date.fromisoformat(max(r[4] for r in rows))
    behind = (today.year - newest.year) * 12 + today.month - newest.month
    if behind > stale_after_months:
        raise ValueError(f"the newest month is {newest:%B %Y}, {behind} months ago; the download looks stuck")


def _download() -> str:
    response = requests.get(URL.format(codes=",".join(SERIES)), headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.text


def edition() -> str:
    return max(r[4] for r in parse(_download()))[:7]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows = parse(_download())
    check_fresh(rows, date.today())
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
