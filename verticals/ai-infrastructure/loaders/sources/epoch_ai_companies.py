"""Revenue and funding of the leading AI labs, from Epoch AI's AI companies dataset.

Epoch AI keeps a public record of the economics of the companies that build foundation models
(https://epoch.ai/data/ai-companies): OpenAI, Anthropic, xAI, Mistral AI, DeepSeek and others. It is one ZIP file,
updated daily, with a CSV per topic. This loader keeps three:

- `ai_companies.csv`: one row per company, with its kind, founding date and total equity funding.
- `ai_companies_revenue_reports.csv`: one row per reported revenue figure. Most are annualised run rates (a month's
  revenue times twelve) or annual recurring revenue; some are revenue for a year, half year or quarter.
- `ai_companies_funding_rounds.csv`: one row per funding round, with the amount raised and the valuation.

Most figures are not audited: Epoch collects them from press reports (the Information, the FT, Reuters and others)
and from what the companies say, and gives each a confidence level (`Confident`, `Likely` or `Uncertain`) and a
source type (`Media report`, `Company disclosure`). Charts show both, so a reader can see a figure is
press-reported.

Raw tables:
- `epoch_ai_companies`: `company, organisation, company_type, product_domains, founded_on, total_equity_funding_usd`.
- `epoch_ai_company_revenue`: `report_id, company, observed_on, annualised_revenue_usd, annualised_revenue_type,
  scope, period_revenue_usd, period_type, confidence, source_type, reported_on, source_url`.
- `epoch_ai_company_funding`: `round_id, company, closed_on, status, round_type, equity_usd, debt_usd,
  valuation_post_money_usd, confidence, reported_on, source_url`.
Blank where Epoch has no figure.

Edition: a short fingerprint of the ZIP file, so a load happens whenever Epoch changes it.

Guards: the files and the columns the models use must be there, every company must have a name, every report id
must be unique within its file, and every number and date must parse.

Licence: Creative Commons Attribution 4.0 (CC BY 4.0). Cite "Epoch AI, 'Data on AI companies'".
"""

from __future__ import annotations

import csv
import hashlib
import io
import zipfile
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique
from loaders.sources.epoch_gpu_clusters import _number
from loaders.sources.http import get

URL = "https://epoch.ai/data/ai_companies.zip"
TIMEOUT = 120

COMPANIES, REVENUE, FUNDING = "epoch_ai_companies", "epoch_ai_company_revenue", "epoch_ai_company_funding"
SCHEMAS: dict[str, Schema] = {
    COMPANIES: [
        ("company", "STRING"), ("organisation", "STRING"), ("company_type", "STRING"), ("product_domains", "STRING"),
        ("founded_on", "DATE"), ("total_equity_funding_usd", "FLOAT64"),
    ],
    REVENUE: [
        ("report_id", "STRING"), ("company", "STRING"), ("observed_on", "DATE"), ("annualised_revenue_usd", "FLOAT64"),
        ("annualised_revenue_type", "STRING"), ("scope", "STRING"), ("period_revenue_usd", "FLOAT64"),
        ("period_type", "STRING"), ("confidence", "STRING"), ("source_type", "STRING"), ("reported_on", "DATE"),
        ("source_url", "STRING"),
    ],
    FUNDING: [
        ("round_id", "STRING"), ("company", "STRING"), ("closed_on", "DATE"), ("status", "STRING"),
        ("round_type", "STRING"), ("equity_usd", "FLOAT64"), ("debt_usd", "FLOAT64"),
        ("valuation_post_money_usd", "FLOAT64"), ("confidence", "STRING"), ("reported_on", "DATE"),
        ("source_url", "STRING"),
    ],
}
# raw table: (file in the ZIP, {raw column: Epoch's heading})
FILES = {
    COMPANIES: ("ai_companies.csv", {
        "company": "Name", "organisation": "Organization (from Organizations)", "company_type": "Company type",
        "product_domains": "Product Domain(s)", "founded_on": "Founding date",
        "total_equity_funding_usd": "Total equity funding"}),
    REVENUE: ("ai_companies_revenue_reports.csv", {
        "report_id": "Id", "company": "Company", "observed_on": "Date",
        "annualised_revenue_usd": "Annualized revenue (USD)", "annualised_revenue_type": "Annualized revenue type",
        "scope": "Scope", "period_revenue_usd": "Period revenue", "period_type": "Period type",
        "confidence": "Confidence", "source_type": "Source type", "reported_on": "Report date",
        "source_url": "Source 1"}),
    FUNDING: ("ai_companies_funding_rounds.csv", {
        "round_id": "Id", "company": "Company", "closed_on": "Close date", "status": "Status", "round_type": "Type",
        "equity_usd": "Funding (equity)", "debt_usd": "Funding (debt)",
        "valuation_post_money_usd": "Valuation (post-money)", "confidence": "Confidence",
        "reported_on": "Report date", "source_url": "Source 1"}),
}


def parse(table: str, text: str) -> list[list[str]]:
    """Raw rows for one table from its CSV text, in the order of `SCHEMAS[table]`."""
    name, columns = FILES[table]
    reader = csv.DictReader(io.StringIO(text))
    missing = [h for h in columns.values() if h not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}")
    types = dict(SCHEMAS[table])
    out = []
    for row in reader:
        values = []
        for column, heading in columns.items():
            value = (row[heading] or "").strip()
            where = f"{name}, {row.get(columns[next(iter(columns))], '')}, {heading}"
            if types[column] == "FLOAT64":
                value = _number(value, where)
            elif types[column] == "DATE" and value:
                date.fromisoformat(value)
            values.append(value)
        if not values[0]:
            raise ValueError(f"{name}: a row has no {next(iter(columns))}")
        out.append(values)
    return out


def read_zip(content: bytes) -> dict[str, list[list[str]]]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = set(archive.namelist())
        tables = {}
        for table, (name, _) in FILES.items():
            if name not in names:
                raise ValueError(f"{name} is not in the ZIP file")
            tables[table] = parse(table, archive.read(name).decode("utf-8-sig"))
    return tables


def _download() -> bytes:
    return get(URL, timeout=TIMEOUT).content


def edition() -> str:
    return hashlib.sha256(_download()).hexdigest()[:12]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    tables = read_zip(_download())
    check_unique(tables[COMPANIES], key=(0,), label="company")
    check_unique(tables[REVENUE], key=(0,), label="revenue report id")
    check_unique(tables[FUNDING], key=(0,), label="funding round id")
    loaded = {}
    for table, rows in tables.items():
        target = workdir / f"{table}.csv"
        with target.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
        loaded[table] = replace_table(client, table, target, SCHEMAS[table])
    return loaded
