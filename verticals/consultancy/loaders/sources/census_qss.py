"""Quarterly revenue and expenses of US consulting industries, from the Census Bureau's Quarterly Services Survey.

The whole survey comes as one zipped CSV (`QSS-mf.csv`) in sections: CATEGORIES, DATA TYPES, ERROR TYPES, GEO
LEVELS, TIME PERIODS, NOTES, DATA UPDATED ON, then DATA, whose rows point into the other sections by index. This
loader keeps the estimates (not the error measures) for every NAICS category under 54 (professional, scientific and
technical services) and the dollar measures: total revenue, total expenses, and revenue from businesses, governments
and households, in millions of dollars, seasonally adjusted and not.

Raw columns: `naics, category, measure, quarter, is_adjusted, value_millions, flag`. `flag` holds a letter Census
uses instead of a number (S: below publication standards, D: withheld, N: not available), with an empty value.

Edition: the "DATA UPDATED ON" line. Every quarter is reloaded each time, because Census revises earlier quarters.

Licence: US government work, public domain. Source: US Census Bureau, Quarterly Services Survey.
"""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique
from loaders.sources.http import BROWSER_HEADERS, download

URL = "https://www.census.gov/econ_getzippedfile/?programCode=QSS"
TABLE = "census_qss"
SCHEMA: Schema = [("naics", "STRING"), ("category", "STRING"), ("measure", "STRING"), ("quarter", "DATE"),
                  ("is_adjusted", "BOOL"), ("value_millions", "FLOAT64"), ("flag", "STRING")]
MEASURES = {"QREV": "revenue", "QEXP": "expenses", "BUS": "revenue_from_businesses",
            "GOV": "revenue_from_governments", "HHD": "revenue_from_households"}
FLAGS = {"S", "D", "N", "X", "Z"}


def sections(text: str) -> dict[str, list[list[str]]]:
    """Split the file into its titled sections; each holds its header row then data rows."""
    out: dict[str, list[list[str]]] = {}
    current = None
    for row in csv.reader(io.StringIO(text)):
        if not row or not any(cell.strip() for cell in row):
            current = None
            continue
        if current is None and len(row) == 1 and row[0].strip().isupper():
            current = row[0].strip()
            out[current] = []
            continue
        if current is not None:
            out[current].append(row)
    return out


def _quarter(name: str) -> str:
    q, year = name.split("-")  # Q3-2026
    return f"{year}-{(int(q[1]) - 1) * 3 + 1:02d}-01"


def parse(text: str) -> tuple[str, list[list]]:
    s = sections(text)
    cats = {r[0]: (r[1], r[2]) for r in s["CATEGORIES"][1:]}
    types = {r[0]: r[1] for r in s["DATA TYPES"][1:]}
    periods = {r[0]: r[1] for r in s["TIME PERIODS"][1:]}
    updated = ",".join(s["DATA UPDATED ON"][0]).strip()
    header = s["DATA"][0]
    if header != ["per_idx", "cat_idx", "dt_idx", "et_idx", "geo_idx", "is_adj", "val"]:
        raise ValueError(f"unexpected DATA header: {header}")
    out = []
    for per, cat, dtype, err, _geo, adj, val in s["DATA"][1:]:
        code, desc = cats[cat]
        measure = MEASURES.get(types.get(dtype, ""))
        if err != "0" or measure is None or not code.startswith("54"):
            continue
        naics = code.rstrip("T")
        category = desc.split(": ", 1)[-1]
        value, flag = (val, "") if val not in FLAGS else ("", val)
        if value:
            float(value)
        out.append([naics, category, measure, _quarter(periods[per]), adj == "1", value, flag])
    return updated, out


def check(rows: list[list]) -> None:
    for naics in ("54", "5412", "5413", "5415", "5416"):
        quarters = {r[3] for r in rows if r[0] == naics and r[2] == "revenue"}
        if len(quarters) < 60:
            raise ValueError(f"NAICS {naics}: revenue for only {len(quarters)} quarters, expected at least 60")


def _text(workdir: Path) -> str:
    target = download(URL, Path(workdir) / "qss.zip", headers=BROWSER_HEADERS)
    with zipfile.ZipFile(target) as z:
        return z.read("QSS-mf.csv").decode("utf-8-sig")


def edition() -> str:
    import tempfile

    with tempfile.TemporaryDirectory() as workdir:
        return parse(_text(Path(workdir)))[0]


def load(client, workdir: Path) -> dict[str, int]:
    _, rows = parse(_text(Path(workdir)))
    check(rows)
    check_unique(rows, key=(0, 2, 3, 4), label="naics, measure, quarter, adjusted")
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
