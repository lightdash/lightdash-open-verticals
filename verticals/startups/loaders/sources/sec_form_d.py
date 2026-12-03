"""Private fundraises filed with the SEC on Form D, from the SEC's quarterly Form D data sets.

A US company selling shares or notes privately (a seed or venture round, for instance) files Form D within 15 days
of the first sale. The SEC publishes every filing as quarterly zip files of tab-separated tables
(https://www.sec.gov/dera/data/form-d). This loader keeps two of them:

- `sec_form_d_issuers`: each company named on a filing (`ISSUERS.tsv`), with its CIK, name, city, state, entity
  type and year of incorporation.
- `sec_form_d_offerings`: what each filing raised and how (`OFFERING.tsv`, with the filing date and form type from
  `FORMDSUBMISSION.tsv`): industry group, revenue range, date of first sale, amount offered, amount sold so far,
  number of investors, and whether it is equity, debt or an amendment.

About two thirds of filings are investment funds; they are dropped here (industry group "Pooled Investment Fund")
to keep the tables to operating companies.

The SEC refuses requests whose User-Agent does not name a contact. The contact is read from the `SEC_USER_AGENT`
environment variable or, failing that, `~/.sec_user_agent`; nothing is written in the code.

Edition: the newest quarter on the landing page, such as `2026q3`.

Guards: every column used must be in each file, accession numbers are unique per table, amounts parse, and at least
`MINIMUM_QUARTERS` quarters were read.

Licence: public records, free to reuse.
"""

from __future__ import annotations

import csv
import io
import os
import re
import zipfile
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number

LANDING = "https://www.sec.gov/dera/data/form-d"
# Files are 2026q3_d.zip, or 2010q1_d_0.zip for most quarters before 2014.
QUARTER_LINK = re.compile(r'href="([^"]*?(\d{4}q[1-4])_d(?:_\d+)?\.zip)"', re.IGNORECASE)
TIMEOUT = 300
MINIMUM_QUARTERS = 70
FUND = "Pooled Investment Fund"

ISSUERS = "sec_form_d_issuers"
OFFERINGS = "sec_form_d_offerings"
ISSUER_COLUMNS = {  # raw column: SEC heading
    "accession_number": "ACCESSIONNUMBER", "is_primary_issuer": "IS_PRIMARYISSUER_FLAG", "cik": "CIK",
    "entity_name": "ENTITYNAME", "city": "CITY", "state_or_country": "STATEORCOUNTRY",
    "state_or_country_name": "STATEORCOUNTRYDESCRIPTION", "entity_type": "ENTITYTYPE",
    "year_of_incorporation": "YEAROFINC_VALUE_ENTERED",
}
OFFERING_COLUMNS = {
    "accession_number": "ACCESSIONNUMBER", "industry_group": "INDUSTRYGROUPTYPE", "revenue_range": "REVENUERANGE",
    "is_amendment": "ISAMENDMENT", "first_sale_date": "SALE_DATE", "is_equity": "ISEQUITYTYPE", "is_debt": "ISDEBTTYPE",
    "total_offering_amount": "TOTALOFFERINGAMOUNT", "total_amount_sold": "TOTALAMOUNTSOLD",
    "total_investors": "TOTALNUMBERALREADYINVESTED",
}
SUBMISSION_COLUMNS = {"accession_number": "ACCESSIONNUMBER", "filing_date": "FILING_DATE", "form_type": "SUBMISSIONTYPE"}
ISSUER_SCHEMA: Schema = [("quarter", "STRING")] + [(c, "STRING") for c in ISSUER_COLUMNS]
OFFERING_SCHEMA: Schema = [("quarter", "STRING"), ("filing_date", "STRING"), ("form_type", "STRING")] + [
    (c, "STRING") for c in OFFERING_COLUMNS]
AMOUNTS = {"total_amount_sold", "total_investors"}


def _headers() -> dict:
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not agent:
        path = Path.home() / ".sec_user_agent"
        agent = path.read_text().strip() if path.exists() else ""
    if not agent:
        raise RuntimeError("set SEC_USER_AGENT (or ~/.sec_user_agent) to a name and contact; the SEC refuses requests without one")
    return {"User-Agent": agent}


def quarters(page: str) -> dict[str, str]:
    """Quarter label to zip URL, from the landing page."""
    found = {}
    for href, label in QUARTER_LINK.findall(page):
        found[label.lower()] = href if href.startswith("http") else "https://www.sec.gov" + href
    return found


def _table(archive: zipfile.ZipFile, name: str, columns: dict[str, str]) -> list[dict[str, str]]:
    member = next((m for m in archive.namelist() if m.upper().endswith(name)), None)
    if member is None:
        raise ValueError(f"{name} missing from the zip")
    text = archive.read(member).decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE)
    missing = [h for h in columns.values() if h not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}")
    return [{c: (row[h] or "").strip() for c, h in columns.items()} for row in reader]


def parse(archive: zipfile.ZipFile, quarter: str) -> tuple[list[list[str]], list[list[str]]]:
    submissions = {r["accession_number"]: r for r in _table(archive, "FORMDSUBMISSION.TSV", SUBMISSION_COLUMNS)}
    offerings, kept = [], set()
    for row in _table(archive, "OFFERING.TSV", OFFERING_COLUMNS):
        if row["industry_group"] == FUND:
            continue
        for column in ("total_offering_amount", *AMOUNTS):
            # "Indefinite" is a valid offering amount; anything else must be a plain number.
            if not (column == "total_offering_amount" and row[column].lower() == "indefinite"):
                number(row[column], where=f"{quarter} {row['accession_number']} {column}")
        submission = submissions.get(row["accession_number"], {})
        offerings.append([quarter, submission.get("filing_date", ""), submission.get("form_type", "")]
                         + [row[c] for c in OFFERING_COLUMNS])
        kept.add(row["accession_number"])
    issuers = [[quarter] + [r[c] for c in ISSUER_COLUMNS]
               for r in _table(archive, "ISSUERS.TSV", ISSUER_COLUMNS) if r["accession_number"] in kept]
    return issuers, offerings


def edition() -> str:
    response = requests.get(LANDING, headers=_headers(), timeout=TIMEOUT)
    response.raise_for_status()
    return max(quarters(response.text), default="")


def load(client, workdir: Path) -> dict[str, int]:
    headers = _headers()
    response = requests.get(LANDING, headers=headers, timeout=TIMEOUT)
    response.raise_for_status()
    links = quarters(response.text)
    if len(links) < MINIMUM_QUARTERS:
        raise ValueError(f"only {len(links)} quarters listed, expected at least {MINIMUM_QUARTERS}")
    issuers, offerings = [], []
    for quarter, url in sorted(links.items()):
        download = requests.get(url, headers=headers, timeout=TIMEOUT)
        download.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
            i, o = parse(archive, quarter)
        issuers += i
        offerings += o
    check_unique(offerings, key=(3,), label="offering accession number")
    out = {}
    for table, rows, schema in ((ISSUERS, issuers, ISSUER_SCHEMA), (OFFERINGS, offerings, OFFERING_SCHEMA)):
        target = Path(workdir) / f"{table}.csv"
        with target.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
        out[table] = replace_table(client, table, target, schema)
    return out
