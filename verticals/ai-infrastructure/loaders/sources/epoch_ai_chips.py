"""AI chips sold each quarter, and who bought them, from Epoch AI's AI chip sales and AI chip owners datasets.

Epoch AI estimates how many AI chips each designer (Nvidia, Google, AMD, Amazon, Huawei, Cambricon) sold in each
calendar quarter from 2022, by chip, from company reports and analyst estimates
(https://epoch.ai/data/ai-chip-sales). A second dataset splits the chips by the company that owns them: Microsoft,
Meta, Google, Amazon, Oracle, CoreWeave, xAI, China as a whole and everyone else (https://epoch.ai/data/ai-chip-owners).
Each figure has a median and a 5th to 95th percentile range, and computing power is given in H100 equivalents.

Raw tables:

- `epoch_chip_sales`: `designer, chip_type, start_date, end_date, is_incomplete, units, units_low, units_high,
  h100_equivalents, h100_equivalents_low, h100_equivalents_high, chip_power_w, total_power_w, chip_cost_usd,
  cost_usd`. One row per chip and quarter (`timelines_by_chip.csv`).
- `epoch_chip_owners`: `owner, designer, chip_type, start_date, end_date, is_incomplete, units, units_low,
  units_high, h100_equivalents, h100_equivalents_low, h100_equivalents_high, total_power_w`. One row per owner,
  chip and quarter (`quarters_by_chip_type.csv`).

`is_incomplete` is `True` where Epoch marks a quarter as not yet fully counted. Low and high are Epoch's 5th and
95th percentiles.

Edition: a short fingerprint of both zip files.

Guards: the columns used must be there, every period must be one whole calendar quarter, no chip (or owner and chip)
appears twice in a quarter, every number and date must parse, and each table must have at least `MINIMUM_ROWS` rows.

Licence: Creative Commons Attribution 4.0 (CC BY 4.0). Cite Epoch AI.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique
from loaders.sources import epoch_zip

SALES_URL = "https://epoch.ai/data/ai_chip_sales.zip"
OWNERS_URL = "https://epoch.ai/data/ai_chip_owners.zip"
SALES_TABLE, OWNERS_TABLE = "epoch_chip_sales", "epoch_chip_owners"
MINIMUM_ROWS = 100

RANGE = {
    "units": "Number of Units", "units_low": "Number of Units (5th percentile)", "units_high": "Number of Units (95th percentile)",
    "h100_equivalents": "Compute estimate in H100e (median)",
}
SALES_COLUMNS = {
    "designer": "Chip manufacturer", "chip_type": "Chip type", "start_date": "Start date", "end_date": "End date",
    "is_incomplete": "Incomplete", **RANGE,
    "h100_equivalents_low": "H100e (5th percentile)", "h100_equivalents_high": "H100e (95th percentile)",
    "chip_power_w": "Chip TDP (W)", "total_power_w": "Total TDP (W)", "chip_cost_usd": "Chip Cost (USD)",
    "cost_usd": "Cost Estimate (USD)",
}
OWNERS_COLUMNS = {
    "owner": "Owner", "designer": "Chip manufacturer", "chip_type": "Chip type", "start_date": "Start date",
    "end_date": "End date", "is_incomplete": "Incomplete", **RANGE,
    "h100_equivalents_low": "H100e (5th percentile)", "h100_equivalents_high": "H100e (95th percentile)",
    "total_power_w": "Total TDP (W)",
}
NUMBERS = {"units", "units_low", "units_high", "h100_equivalents", "h100_equivalents_low", "h100_equivalents_high",
           "chip_power_w", "total_power_w", "chip_cost_usd", "cost_usd"}
DATES = {"start_date", "end_date"}


def _schema(columns: dict[str, str]) -> Schema:
    kinds = {**{c: "FLOAT64" for c in NUMBERS}, **{c: "DATE" for c in DATES}, "is_incomplete": "BOOL"}
    return [(c, kinds.get(c, "STRING")) for c in columns]


def check_quarters(rows: list[list[str]], columns: dict[str, str], label: str) -> None:
    """Every row must cover exactly one calendar quarter, so figures can be added up by quarter."""
    start, end = list(columns).index("start_date"), list(columns).index("end_date")
    for row in rows:
        first = date.fromisoformat(row[start])
        month = first.month + 3
        last = date(first.year + (month > 12), (month - 1) % 12 + 1, 1) - timedelta(days=1)
        if first.day != 1 or first.month % 3 != 1 or date.fromisoformat(row[end]) != last:
            raise ValueError(f"{label}: {row[start]} to {row[end]} is not one calendar quarter")


def _flag(rows: list[list[str]], columns: dict[str, str]) -> list[list[str]]:
    at = list(columns).index("is_incomplete")
    for row in rows:
        row[at] = "true" if row[at].lower() == "true" else "false"
    return rows


def read(blob: bytes, file: str, columns: dict[str, str], key: tuple[str, ...], label: str) -> list[list[str]]:
    rows = _flag(epoch_zip.parse(epoch_zip.member(blob, file), columns, numbers=NUMBERS, dates=DATES, label=label), columns)
    rows = [r for r in rows if r[list(columns).index("start_date")]]
    check_quarters(rows, columns, label)
    check_unique(rows, key=tuple(list(columns).index(k) for k in key), label=", ".join(key))
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"{label}: only {len(rows)} rows, expected at least {MINIMUM_ROWS}; the file looks truncated")
    return rows


def edition() -> str:
    return epoch_zip.fingerprint(epoch_zip.fetch(SALES_URL), epoch_zip.fetch(OWNERS_URL))


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    sales = read(epoch_zip.fetch(SALES_URL), "timelines_by_chip.csv", SALES_COLUMNS, ("designer", "chip_type", "start_date"), "chip sales")
    owners = read(epoch_zip.fetch(OWNERS_URL), "quarters_by_chip_type.csv", OWNERS_COLUMNS, ("owner", "chip_type", "start_date"), "chip owners")
    return {
        SALES_TABLE: replace_table(client, SALES_TABLE, epoch_zip.write(sales, workdir / f"{SALES_TABLE}.csv"), _schema(SALES_COLUMNS)),
        OWNERS_TABLE: replace_table(client, OWNERS_TABLE, epoch_zip.write(owners, workdir / f"{OWNERS_TABLE}.csv"), _schema(OWNERS_COLUMNS)),
    }
