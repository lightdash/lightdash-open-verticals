"""ONS Price Index of Private Rents, UK: monthly price statistics.

One workbook per monthly release, with a new file name each time, so the file is found through the
ONS JSON pages (see `loaders.sources.ons`). `Table 1` holds everything: row 1 is a title, row 2 a
sentence, row 3 the header and data starts on row 4. It is long by area and month and wide by
measure: `Time period`, `Area code`, `Area name`, `Region or country name`, then index, monthly
change, annual change and rental price for the whole market and for each of four bedroom bands and
four property types (40 columns). The index base is January 2023 = 100.

The first column is a real Excel date, written to the raw table as `YYYY-MM-01` text. Missing
values (`[x]`, `[z]`) become empty. Area codes are kept as published, so Northern Ireland areas
have no code and can only be told apart by name. Each release can revise the whole back series, so
the table is replaced in full.
"""

from __future__ import annotations

from pathlib import Path

from loaders.bq import replace_table
from loaders.sheets import write_csv
from loaders.sources import http, ons

DATASET = "/economy/inflationandpriceindices/datasets/priceindexofprivaterentsukmonthlypricestatistics"
TABLE = "ons_rents"

BREAKDOWNS = ["", " one bed", " two bed", " three bed", " four or more bed",
              " detached", " semidetached", " terraced", " flat maisonette"]
MEASURES = ["Index", "Monthly change", "Annual change", "Rental price"]
HEADER = ["Time period", "Area code", "Area name", "Region or country name"] + [
    f"{measure}{breakdown}" for breakdown in BREAKDOWNS for measure in MEASURES]

COLUMNS = [ons.raw_name(h) for h in HEADER]
TEXT_COLUMNS = set(COLUMNS[:4])
SCHEMA = [(c, "STRING" if c in TEXT_COLUMNS else "FLOAT64") for c in COLUMNS]


def edition() -> str:
    """The date of the newest release, from the ONS landing page."""
    return ons.release_date(DATASET)


def check_window(rows: list[list[str]], *, released: str) -> None:
    ons.check_window(rows, released=released, first="2015-01-01")


def convert(workbook: Path, target: Path, *, released: str | None = None) -> Path:
    """Write `Table 1` of the workbook as a CSV with a header row.

    With `released` (the release date), also check the months cover the expected window and are not stale.
    """
    columns, rows = ons.read_table_one(workbook, HEADER)
    if released is not None:
        check_window(rows, released=released)
    return write_csv([columns, *rows], target)


def load(client, workdir: Path) -> dict[str, int]:
    released = ons.release_date(DATASET)
    workbook = http.download(ons.current_file_url(DATASET), workdir / "ons_rents.xlsx")
    csv_file = convert(workbook, workdir / "ons_rents.csv", released=released)
    return {TABLE: replace_table(client, TABLE, csv_file, SCHEMA, skip_leading_rows=1)}
