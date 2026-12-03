"""Built from the SEC's documented Form D column names; check against a real quarter once the loader has run."""
import io
import zipfile

import pytest

from loaders.sources.sec_form_d import ISSUER_COLUMNS, OFFERING_COLUMNS, SUBMISSION_COLUMNS, parse, quarters


def tsv(columns, *rows):
    headers = list(columns.values())
    lines = ["\t".join(headers)] + ["\t".join(row.get(h, "") for h in headers) for row in rows]
    return "\n".join(lines)


def archive(offerings, issuers, submissions):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("2026Q3_d/OFFERING.tsv", tsv(OFFERING_COLUMNS, *offerings))
        z.writestr("2026Q3_d/ISSUERS.tsv", tsv(ISSUER_COLUMNS, *issuers))
        z.writestr("2026Q3_d/FORMDSUBMISSION.tsv", tsv(SUBMISSION_COLUMNS, *submissions))
    return zipfile.ZipFile(buffer)


def test_funds_are_dropped_and_filing_dates_joined():
    z = archive(
        [{"ACCESSIONNUMBER": "1", "INDUSTRYGROUPTYPE": "Other Technology", "TOTALAMOUNTSOLD": "2500000", "TOTALOFFERINGAMOUNT": "Indefinite"},
         {"ACCESSIONNUMBER": "2", "INDUSTRYGROUPTYPE": "Pooled Investment Fund", "TOTALAMOUNTSOLD": "9"}],
        [{"ACCESSIONNUMBER": "1", "ENTITYNAME": "Onlook Inc."}, {"ACCESSIONNUMBER": "2", "ENTITYNAME": "Some Fund LP"}],
        [{"ACCESSIONNUMBER": "1", "FILING_DATE": "2026-07-01", "SUBMISSIONTYPE": "D"}])
    issuers, offerings = parse(z, "2026q3")
    assert [r[4] for r in issuers] == ["Onlook Inc."]
    assert offerings[0][:4] == ["2026q3", "2026-07-01", "D", "1"]


def test_a_word_in_an_amount_stops_the_load():
    z = archive([{"ACCESSIONNUMBER": "1", "INDUSTRYGROUPTYPE": "Other", "TOTALAMOUNTSOLD": "lots"}], [], [])
    with pytest.raises(ValueError, match="not a plain number"):
        parse(z, "2026q3")


def test_quarters_are_read_from_links():
    page = '<a href="/files/dera/data/form-d-data-sets/2026q3_d.zip">x</a> <a href="https://www.sec.gov/files/2025Q4_d.zip">y</a>'
    assert quarters(page) == {"2026q3": "https://www.sec.gov/files/dera/data/form-d-data-sets/2026q3_d.zip",
                              "2025q4": "https://www.sec.gov/files/2025Q4_d.zip"}


def test_older_quarters_with_numbered_suffix_are_read():
    page = '<a href="/files/structureddata/data/form-d-data-sets/2010q1_d_0.zip">x</a>'
    assert quarters(page) == {"2010q1": "https://www.sec.gov/files/structureddata/data/form-d-data-sets/2010q1_d_0.zip"}
