"""ONS private rent price median and quartiles, England and Wales.

A separate dataset from the price index, first released on 18 November 2026. Its single edition is
called `current`; the file is found through the ONS JSON pages (see `loaders.sources.ons`).
`Table 1` holds everything: row 1 is a title, row 2 a sentence, row 3 the header and data starts on
row 4. It is long by area and month: `Time period`, `Area code`, `Area name`, `Region or country
name`, then for all categories and for studio, one, two, three and four or more bedrooms the count of
rents and the lower quartile, median and upper quartile rent in pounds (28 columns). Local
authorities in England and Wales only; City of London and Isles of Scilly are not published.

The publisher's caveat, quoted from the dataset page: "These monthly rent price estimates apply to a
given monthly time period and are not directly comparable with estimates for other time periods
because no adjustment has been made to account for changes in the rental sector or collected rents
over time." The file holds only the latest 12 months, so it is a snapshot, not a trend. It is also
not comparable with the average rents in the price index (`ons_rents`).

The first column is a real Excel date, written to the raw table as `YYYY-MM-01` text. Suppressed or
missing values (`[c]`, `[u]`, `[x]`, `[z]`) become empty, never zero. The table is replaced in full.
"""

from __future__ import annotations

from pathlib import Path

from loaders.bq import replace_table
from loaders.sheets import write_csv
from loaders.sources import http, ons

DATASET = "/peoplepopulationandcommunity/housing/datasets/privaterentpricemedianandquartilesenglandandwales"
TABLE = "ons_rent_quartiles"

# The publisher words these inconsistently, and the first price header has a leading space; the
# header check ignores edge spaces, but nothing else.
HEADER = [
    "Time period", "Area code", "Area name", "Region or country name",
    "Count of All categories", " All Lower Quartile (£)", "All Median (£)", "All Upper quartile (£)",
    "Count of rents Studio", "Lower quartile Studio (£)", "Median Studio (£)", "Upper quartile Studio (£)",
    "Count of rents One Bedrooms", "Lower quartile One Bedrooms (£)", "Median One Bedrooms (£)", "Upper quartile One Bedrooms (£)",
    "Count of rents Two Bedrooms", "Lower quartile Two Bedrooms (£)", "Median Two Bedrooms (£)", "Upper quartile Two Bedrooms (£)",
    "Count of rents Three Bedrooms", "Lower quartile Three Bedrooms (£)", "Median Three Bedrooms (£)", "Upper quartile Three Bedrooms (£)",
    "Count of Four or more Bedrooms", "Lower quartile Four or more bedrooms (£)", "Median Four or more bedrooms (£)", "Upper quartile Four or more bedrooms (£)",
]

COLUMNS = [ons.raw_name(h) for h in HEADER]
TEXT_COLUMNS = set(COLUMNS[:4])
SCHEMA = [(c, "STRING" if c in TEXT_COLUMNS else "FLOAT64") for c in COLUMNS]


def edition() -> str:
    """The date of the newest release, from the ONS landing page."""
    return ons.release_date(DATASET)


def check_window(rows: list[list[str]], *, released: str) -> None:
    ons.check_window(rows, released=released, count=12)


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
    workbook = http.download(ons.current_file_url(DATASET), workdir / "ons_rent_quartiles.xlsx")
    csv_file = convert(workbook, workdir / "ons_rent_quartiles.csv", released=released)
    return {TABLE: replace_table(client, TABLE, csv_file, SCHEMA, skip_leading_rows=1)}
