"""Bank of England interest rates: Bank Rate and the quoted mortgage rates, from the Bank's statistical database.

One request to `https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp` with `CSVF=CN` (long format, no
titles), `Datefrom=01/Jan/1963` (earlier than any series, so each comes from the first date the Bank serves) and
`Dateto=now`. The address never changes, so the edition label is the newest date in the response (ISO), which moves every
working day because Bank Rate is daily.

Series, codes as confirmed on 26 November 2026 by asking the database for them with `CSVF=TT`, with the Bank's own wording
and the name used in the `series_name` column:

  IUDBEDR   bank_rate         "Official Bank Rate". Daily on working days from 2 January 1975.
  IUMBV34   fixed_2yr_75ltv   "Monthly interest rate of UK monetary financial institutions (excl. Central Bank) sterling 2 year
                              (75% LTV) fixed rate mortgage to households (in percent) not seasonally adjusted". Monthly.
  IUMBV42   fixed_5yr_75ltv   "Monthly interest rate of UK monetary financial institutions (excl. Central Bank) sterling 5 year
                              (75% LTV) fixed rate mortgage to households (in percent) not seasonally adjusted". Monthly.
  IUMTLMV   revert_to_rate    "Monthly interest rate of UK monetary financial institutions (excl. Central Bank) sterling
                              revert-to-rate mortgage to households (in percent) not seasonally adjusted". Monthly.

`IUMTLMV` is the live series that replaced the standard variable rate: the one the Bank still titles "standard variable
rate mortgage to households" (`CFMBX2D`) was discontinued and holds only January 2011 to December 2015. The three
monthly series run from 31 January 1995 and are stamped with the last day of the month. Values are percentages as plain
decimals (`4`, `5.39`).

Raw columns: `date, series_code, series_name, value`, long, one row per observation (the `CN` layout returns only real
observations, so nothing is blank). The date is `DD Mon YYYY` in the response and ISO in the table.

Licence. The Bank's legal page (https://www.bankofengland.co.uk/legal, which the database's "Terms and Conditions" link
points to) says: "The information made available via the Database is the copyright of the Governor and Company of the
Bank, unless otherwise stated. Reproduction of data in the Database is subject to the terms of the UK Open Government
Licence, allowing and encouraging free and flexible data reuse." It prescribes attribution wording only for SONIA, which
is not loaded here, and excludes "selected exchange rate data and series" and the Crown Dependencies' institutions' data,
none of which is loaded. The attribution line used is therefore the Open Government Licence default: "Source: Bank of
England. Contains public sector information licensed under the Open Government Licence v3.0." Take figures from the
database only: the rest of the Bank's website is licensed for non-commercial use.

The Bank blocks the default python-requests User-Agent (HTTP 403, a small HTML page), so a browser-like one is sent. An
unknown series code does not fail cleanly: the Bank answers HTTP 302 with `content-type: application/csv` and an HTML
body pointing at `ErrorPage.asp?ei=1131`, and following the redirect would hand back an HTML page as data. Redirects are
therefore not followed, and a redirect, any other status, or a body that is not the CSV raises.

Guards: the header must be `DATE,SERIES,VALUE` and every line must have three cells; dates must parse (the month name is
read from a fixed table, not the locale); values must be plain numbers and not blank; every requested series must come
back with data and no other; no repeated (series, date); each series must start on the date in `FIRST_DATES` (so a
truncated history raises); monthly series must be stamped with the last day of the month and run without a missing
month; and the newest observation of each series must be recent: 10 days for daily Bank Rate and 75 days for a monthly
series, raising with the series and the date. The 75 days are not the 45 first suggested: the Bank adds a month's figures
about four weeks after the month ends, so just before the next update the newest figure is nearly two months old (up to
61 days), and 45 days would fail on a normal timetable. Seventy five leaves two weeks for a late update. What was actually
observed, so the next person can tighten it: on 26 November 2026 the three monthly series ended on 31 October 2026 (26 days
old); the recon file saw the same on 25 November 2026 and the loan series `CFMHSDE` ending 30 September 2026. Only these two
snapshots exist; the dates the Bank added each month's figures were not recorded, so 75 days is a reasoned limit, not a
measured one.

Also checked: Bank Rate may not go more than 10 days without an observation (the longest gap in its real history, from
2 January 1975, is 5 days, over Easter and Christmas, and 94 of the gaps are 5 days), and the three monthly series must
all end in the same month.
"""

from __future__ import annotations

import calendar
import csv
import io
from datetime import date
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods, check_unique, number
from loaders.sources import http

URL = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/1963&Dateto=now"
       "&SeriesCodes={codes}&CSVF=CN&UsingCodes=Y&VPD=Y&VFD=N")
TABLE = "boe_rates"
HEADER = ["DATE", "SERIES", "VALUE"]
SERIES = {"IUDBEDR": "bank_rate", "IUMBV34": "fixed_2yr_75ltv", "IUMBV42": "fixed_5yr_75ltv", "IUMTLMV": "revert_to_rate"}
DAILY = {"IUDBEDR"}
FIRST_DATES = {"IUDBEDR": date(1975, 1, 2), "IUMBV34": date(1995, 1, 31), "IUMBV42": date(1995, 1, 31),
               "IUMTLMV": date(1995, 1, 31)}
MAX_AGE_DAYS = {"daily": 10, "monthly": 75}
MAX_GAP_DAYS = 10  # longest gap in the real Bank Rate history: 5 days (Easter, Christmas)
SCHEMA: Schema = [("date", "DATE"), ("series_code", "STRING"), ("series_name", "STRING"), ("value", "FLOAT64")]
_MONTHS = {name: index for index, name in enumerate(calendar.month_abbr) if name}


def _today() -> date:
    return date.today()


def parse_date(text: str, *, line: int) -> date:
    """`02 Jan 1975` -> a date. The month name is read from a fixed table, so the system locale cannot change the result."""
    parts = text.split(" ")
    if len(parts) == 3 and parts[0].isdigit() and parts[2].isdigit() and parts[1] in _MONTHS and len(parts[0]) == 2 and len(parts[2]) == 4:
        try:
            return date(int(parts[2]), _MONTHS[parts[1]], int(parts[0]))
        except ValueError:
            pass
    raise ValueError(f"line {line}: date {text!r} is not a real date like 02 Jan 1975")


def fetch() -> str:
    """The response body for all four series, or an error naming what the Bank did instead."""
    response = requests.get(URL.format(codes=",".join(SERIES)), headers=http.BROWSER_HEADERS, allow_redirects=False,
                            timeout=http.TIMEOUT)
    if 300 <= response.status_code < 400:
        raise ValueError(f"Bank of England answered HTTP {response.status_code}, a redirect to its error page: an unknown "
                         f"series code in {', '.join(SERIES)}")
    if response.status_code != 200:
        raise ValueError(f"Bank of England answered HTTP {response.status_code} instead of the CSV (a browser-like User-Agent "
                         f"is required)")
    return response.content.decode("utf-8-sig")


def check_current(newest: dict[str, date], today: date) -> None:
    """Raise naming the series and date if the newest observation of any series is older than its limit."""
    for code, latest in newest.items():
        kind = "daily" if code in DAILY else "monthly"
        age = (today - latest).days
        if age > MAX_AGE_DAYS[kind]:
            raise ValueError(f"{code}: newest observation {latest.isoformat()} is {age} days old, more than "
                             f"{MAX_AGE_DAYS[kind]} days for a {kind} series")


def _month(day: date) -> int:
    return day.year * 12 + day.month - 1


def _show_month(months: int) -> str:
    return f"{months // 12}-{months % 12 + 1:02d}"


def read_rates(text: str, *, today: date, first: dict[str, date] | None = None) -> tuple[list[list[str]], date]:
    """Check the response and return (rows `[iso date, code, name, value]` in file order, newest date).

    `first` maps series codes to the date each must start on; `FIRST_DATES` unless given.
    """
    first = FIRST_DATES if first is None else first
    if text.lstrip().startswith("<"):
        raise ValueError("the Bank's response is not the CSV (it starts like a web page, which it sends for an unknown series "
                         "code or a refused request)")
    reader = csv.reader(io.StringIO(text))
    header = next(reader, [])
    if header != HEADER:
        raise ValueError(f"the Bank's response should start with the header {','.join(HEADER)}, found {','.join(header)!r}")
    rows, dates = [], {code: [] for code in SERIES}
    for line_cells in reader:
        line = reader.line_num
        if not line_cells:
            continue
        if len(line_cells) != 3:
            raise ValueError(f"line {line} has {len(line_cells)} cells, expected 3")
        when, code, value = line_cells
        if code not in SERIES:
            raise ValueError(f"line {line}: series {code} was not requested")
        day = parse_date(when, line=line)
        if value == "":
            raise ValueError(f"line {line}: the value of {code} on {when} is blank")
        number(value, where=f"line {line}")
        rows.append([day.isoformat(), code, SERIES[code], value])
        dates[code].append(day)

    check_unique(rows, key=[1, 0], label="series code, date")
    for code, days in dates.items():
        if not days:
            raise ValueError(f"{code}: the Bank returned no data for this series")
        if code in first and min(days) != first[code]:
            raise ValueError(f"{code}: should start on {first[code].isoformat()} but starts on {min(days).isoformat()}")
        if code in DAILY:
            ordered = sorted(days)
            for before, after in zip(ordered, ordered[1:]):
                if (after - before).days > MAX_GAP_DAYS:
                    raise ValueError(f"{code}: no observation between {before.isoformat()} and {after.isoformat()}, "
                                     f"{(after - before).days} days, more than {MAX_GAP_DAYS}")
        else:
            for day in days:
                if day.day != calendar.monthrange(day.year, day.month)[1]:
                    raise ValueError(f"{code}: {day.isoformat()} is not the last day of its month")
            try:
                check_periods(sorted(_month(d) for d in days), noun="month", show=_show_month)
            except ValueError as error:
                raise ValueError(f"{code}: {error}") from None
    newest = {code: max(days) for code, days in dates.items()}
    ends = {code: _show_month(_month(newest[code])) for code in newest if code not in DAILY}
    if len(set(ends.values())) > 1:
        raise ValueError("the monthly series do not end in the same month: "
                         + ", ".join(f"{code} ends {month}" for code, month in sorted(ends.items(), key=lambda item: item[1])))
    check_current(newest, today)
    return rows, max(newest.values())


def edition() -> str:
    _, newest = read_rates(fetch(), today=_today(), first={})
    return newest.isoformat()


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows, _ = read_rates(fetch(), today=_today())
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
