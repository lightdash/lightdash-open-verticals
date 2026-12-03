"""The world's large AI computing clusters, from Epoch AI's GPU clusters dataset.

Epoch AI keeps a public list of GPU and other AI chip clusters (https://epoch.ai/data/gpu-clusters): who owns each,
where it is, when it started running, how many chips of which kind, its computing power in H100 equivalents, its
power draw and an estimated hardware cost. Clusters in China and Hong Kong are anonymised and rounded to one
significant figure in the public file. The file is refreshed daily as a CSV.

A cluster built in phases appears once per phase. Each phase's figures are the whole cluster at that point, and
`builds_upon` names the phase before, so the models subtract it to get what each phase added.

Raw columns: `name, status, certainty, country, owner, users, sector, first_operational_date, primary_chip,
chip_supplier, total_chips, h100_equivalents, power_capacity_mw, hardware_cost_usd, builds_upon, superseded_by,
latitude, longitude`. Blank where Epoch has no figure.

Edition: a short fingerprint of the file, so a load happens whenever Epoch changes it.

Clusters in China are all named `Anonymized Chinese System`; they are numbered in file order (`... 1`, `... 2`) so
every row has its own name.

Guards: the columns the models use must be there, at least `MINIMUM_ROWS` clusters, no other name twice, and every
number and date must parse.

Licence: Creative Commons Attribution 4.0 (CC BY 4.0). Cite Epoch AI.
"""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number
from loaders.sources.http import get

URL = "https://epoch.ai/data/gpu_clusters.csv"
TABLE = "epoch_gpu_clusters"
SCHEMA: Schema = [
    ("name", "STRING"), ("status", "STRING"), ("certainty", "STRING"), ("country", "STRING"), ("owner", "STRING"),
    ("users", "STRING"), ("sector", "STRING"), ("first_operational_date", "DATE"), ("primary_chip", "STRING"),
    ("chip_supplier", "STRING"), ("total_chips", "FLOAT64"), ("h100_equivalents", "FLOAT64"),
    ("power_capacity_mw", "FLOAT64"), ("hardware_cost_usd", "FLOAT64"), ("builds_upon", "STRING"),
    ("superseded_by", "STRING"), ("latitude", "FLOAT64"), ("longitude", "FLOAT64"),
]
# raw column: Epoch's heading
COLUMNS = {
    "name": "Name", "status": "Status", "certainty": "Certainty", "country": "Country", "owner": "Owner",
    "users": "Users", "sector": "Sector", "first_operational_date": "First Operational Date",
    "primary_chip": "Chip type (primary)", "chip_supplier": "GPU Supplier (primary)",
    "total_chips": "Total number of AI chips", "h100_equivalents": "H100 equivalents",
    "power_capacity_mw": "Power Capacity (MW)", "hardware_cost_usd": "Hardware Cost", "builds_upon": "Builds Upon",
    "superseded_by": "Superseded by", "latitude": "latitude", "longitude": "longitude",
}
NUMBERS = {"total_chips", "h100_equivalents", "power_capacity_mw", "hardware_cost_usd", "latitude", "longitude"}
MINIMUM_ROWS = 300
ANONYMOUS = "Anonymized Chinese System"
TIMEOUT = 120


def _number(text: str, where: str) -> str:
    """Epoch writes some numbers in exponent form (`1.5e+16`); turn those into plain decimals before checking."""
    text = text.strip()
    if text and any(c in text for c in "eE"):
        try:
            text = format(float(text), "f")
        except ValueError:
            pass
    return number(text, where=where)


def parse(text: str) -> list[list[str]]:
    reader = csv.DictReader(io.StringIO(text))
    missing = [h for h in COLUMNS.values() if h not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    out = []
    anonymous = 0
    for row in reader:
        if row["Name"].strip().startswith(ANONYMOUS):
            anonymous += 1
            row["Name"] = f"{ANONYMOUS} {anonymous}"
        values = []
        for column, heading in COLUMNS.items():
            value = (row[heading] or "").strip()
            where = f"{row['Name']}, {heading}"
            if column in NUMBERS:
                value = _number(value, where)
            elif column == "first_operational_date" and value:
                date.fromisoformat(value)
            values.append(value)
        out.append(values)
    return out


def _download() -> str:
    return get(URL, timeout=TIMEOUT).content.decode("utf-8-sig")


def edition() -> str:
    return hashlib.sha256(_download().encode()).hexdigest()[:12]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    rows = parse(_download())
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"only {len(rows)} clusters, expected at least {MINIMUM_ROWS}; the file looks truncated")
    check_unique(rows, key=(0,), label="cluster name")
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
