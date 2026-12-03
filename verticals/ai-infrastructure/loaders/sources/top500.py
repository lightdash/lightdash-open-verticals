"""The 500 fastest public supercomputers twice a year from June 2012, from the TOP500 list.

TOP500 (https://top500.org) ranks the world's 500 most powerful publicly known computers each June and November by
how fast they run the LINPACK benchmark. Each list is a spreadsheet with no login:
`https://top500.org/lists/top500/{year}/{month}/download/TOP500_{year}{month}.xlsx` from June 2020 and the older
Excel format (`.xls`) before that. The loader starts at June 2012, the first list with a column for each system's
accelerator (the GPUs or other co-processors next to its CPUs), which is how AI chips show up in supercomputers.

Raw columns: `list_date, rank, system_id, name, computer, site, manufacturer, country, continent, installed_year,
segment, total_cores, accelerator_cores, rmax_tflops, rpeak_tflops, power_kw, processor, accelerator`. One row per
list and rank. `list_date` is the first day of the list's month. Speeds are in teraflops (trillions of calculations a
second): lists before November 2017 give them in gigaflops, so they are divided by 1,000. `accelerator` is blank
where the list says `None`. `system_id` is blank on lists that do not give it. Power is blank where not reported.

Edition: the newest list published, as `YYYY-MM`. Every list is reloaded, since TOP500 occasionally corrects old ones.

Guards: each list must hold ranks 1 to 500 once each, every June and November list from June 2012 to the newest
must be there, the columns the models use must be in every file, and every figure must be a number.

Licence: TOP500 states no open licence; the site says "Copyright 1993-2026 TOP500.org" (https://top500.org/imprint/)
and gives the lists as free downloads. No open source covers the same systems, so it is included at Josh's
decision, 2026-12-03. Cite TOP500.org.
"""

from __future__ import annotations

import csv
import time
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique
from loaders.sources.http import BROWSER_HEADERS, download

BASE = "https://top500.org/lists/top500/{year}/{month:02d}/download/TOP500_{year}{month:02d}.{ext}/"
TABLE = "top500_systems"
SCHEMA: Schema = [
    ("list_date", "DATE"), ("rank", "INT64"), ("system_id", "STRING"), ("name", "STRING"), ("computer", "STRING"),
    ("site", "STRING"), ("manufacturer", "STRING"), ("country", "STRING"), ("continent", "STRING"),
    ("installed_year", "INT64"), ("segment", "STRING"), ("total_cores", "INT64"), ("accelerator_cores", "INT64"),
    ("rmax_tflops", "FLOAT64"), ("rpeak_tflops", "FLOAT64"), ("power_kw", "FLOAT64"), ("processor", "STRING"),
    ("accelerator", "STRING"),
]
FIRST_LIST = (2012, 6)
MONTHS = (6, 11)
RANKS = 500
PAUSE = 0.5
# raw column: the headings it has had, newest first
HEADINGS = {
    "rank": ("Rank",), "system_id": ("System ID",), "name": ("Name",), "computer": ("Computer",), "site": ("Site",),
    "manufacturer": ("Manufacturer",), "country": ("Country",), "continent": ("Continent",),
    "installed_year": ("Year",), "segment": ("Segment",), "total_cores": ("Total Cores",),
    "accelerator_cores": ("Accelerator/Co-Processor Cores",), "rmax_tflops": ("Rmax [TFlop/s]", "Rmax"),
    "rpeak_tflops": ("Rpeak [TFlop/s]", "Rpeak"), "power_kw": ("Power (kW)", "Power"), "processor": ("Processor",),
    "accelerator": ("Accelerator/Co-Processor",),
}
OPTIONAL = {"system_id"}
INTEGERS = {"rank", "installed_year", "total_cores", "accelerator_cores"}
FLOATS = {"rmax_tflops", "rpeak_tflops", "power_kw"}
GIGAFLOP_HEADINGS = {"Rmax", "Rpeak"}


def lists_until(newest: tuple[int, int]) -> list[tuple[int, int]]:
    """Every June and November list from `FIRST_LIST` to `newest`, oldest first."""
    out = []
    for year in range(FIRST_LIST[0], newest[0] + 1):
        for month in MONTHS:
            if FIRST_LIST <= (year, month) <= newest:
                out.append((year, month))
    return out


def _figure(value, where: str, integer: bool):
    if value is None or value == "":
        return ""
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if not text:
            return ""
        try:
            value = float(text)
        except ValueError:
            raise ValueError(f"{where}: {value!r} is not a number") from None
    if not isinstance(value, (int, float)):
        raise ValueError(f"{where}: {value!r} is not a number")
    if integer:
        if float(value) != int(value):
            raise ValueError(f"{where}: {value!r} is not a whole number")
        return int(value)
    return float(value)


def read_list(rows: list[tuple], year: int, month: int) -> list[list]:
    """Raw rows for one list from its sheet's rows: a heading row, then one row per system."""
    if not rows:
        raise ValueError(f"{year}-{month:02d}: the sheet is empty")
    headings = [str(h).strip() if h is not None else "" for h in rows[0]]
    positions, scale = {}, {}
    for column, names in HEADINGS.items():
        found = next((n for n in names if n in headings), None)
        if found is None:
            if column in OPTIONAL:
                continue
            raise ValueError(f"{year}-{month:02d}: no {names[0]!r} column")
        positions[column] = headings.index(found)
        scale[column] = 1000 if found in GIGAFLOP_HEADINGS else 1
    list_date = date(year, month, 1).isoformat()
    out = []
    for row in rows[1:]:
        if not row or row[positions["rank"]] in (None, ""):
            continue
        values = [list_date]
        for column, _ in SCHEMA[1:]:
            if column not in positions:
                values.append("")
                continue
            raw = row[positions[column]] if positions[column] < len(row) else None
            where = f"{year}-{month:02d} rank {row[positions['rank']]}, {column}"
            if column in INTEGERS:
                values.append(_figure(raw, where, integer=True))
            elif column in FLOATS:
                figure = _figure(raw, where, integer=False)
                values.append(figure if figure == "" else round(figure / scale[column], 6))
            else:
                text = "" if raw is None else str(raw).strip()
                if column == "system_id" and text.endswith(".0"):
                    text = text[:-2]
                if column == "accelerator" and text == "None":
                    text = ""
                values.append(text)
        out.append(values)
    return out


def check_lists(rows: list[list], expected: list[tuple[int, int]]) -> None:
    by_list: dict[str, list[int]] = {}
    for r in rows:
        by_list.setdefault(r[0], []).append(r[1])
    wanted = [date(y, m, 1).isoformat() for y, m in expected]
    missing = [d for d in wanted if d not in by_list]
    if missing:
        raise ValueError(f"lists missing: {missing}")
    for list_date, ranks in by_list.items():
        if sorted(ranks) != list(range(1, RANKS + 1)):
            raise ValueError(f"{list_date}: ranks are not 1 to {RANKS} once each ({len(ranks)} rows)")


def _fetch(year: int, month: int, workdir: Path) -> list[tuple] | None:
    """The list's rows, or None if TOP500 has not published it. Newer lists are .xlsx, older ones .xls."""
    import requests

    for ext in ("xlsx", "xls"):
        target = Path(workdir) / f"TOP500_{year}{month:02d}.{ext}"
        try:
            download(BASE.format(year=year, month=month, ext=ext), target, headers=BROWSER_HEADERS)
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code == 404:
                continue
            raise
        if target.read_bytes()[:5].lower().startswith(b"<"):
            continue  # an HTML error page
        if ext == "xlsx":
            from openpyxl import load_workbook

            return list(load_workbook(target, read_only=True).worksheets[0].iter_rows(values_only=True))
        import xlrd

        sheet = xlrd.open_workbook(target, logfile=open("/dev/null", "w")).sheet_by_index(0)
        return [tuple(sheet.row_values(i)) for i in range(sheet.nrows)]
    return None


def newest_list(workdir: Path, today: date | None = None) -> tuple[int, int]:
    """The newest June or November list TOP500 has published, looking back a year."""
    today = today or date.today()
    candidates = [(y, m) for y in (today.year, today.year - 1) for m in reversed(MONTHS) if (y, m) <= (today.year, today.month)]
    for year, month in candidates:
        if _fetch(year, month, workdir) is not None:
            return year, month
        time.sleep(PAUSE)
    raise ValueError("no TOP500 list found in the last year")


def edition() -> str:
    import tempfile

    with tempfile.TemporaryDirectory() as workdir:
        year, month = newest_list(Path(workdir))
    return f"{year}-{month:02d}"


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    expected = lists_until(newest_list(workdir))
    rows = []
    for year, month in expected:
        sheet = _fetch(year, month, workdir)
        if sheet is None:
            raise ValueError(f"the {year}-{month:02d} list could not be downloaded")
        rows += read_list(sheet, year, month)
        time.sleep(PAUSE)
    check_unique(rows, key=(0, 1), label="list, rank")
    check_lists(rows, expected)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
