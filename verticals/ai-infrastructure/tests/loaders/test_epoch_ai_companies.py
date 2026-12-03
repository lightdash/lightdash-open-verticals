import io
import zipfile

import pytest

from loaders.sources import epoch_ai_companies
from loaders.sources.epoch_ai_companies import COMPANIES, FILES, FUNDING, REVENUE, parse, read_zip


def csv_text(table, rows):
    headings = list(FILES[table][1].values())
    lines = [",".join(headings)] + [",".join(r) for r in rows]
    return "\n".join(lines) + "\n"


REVENUE_ROW = ["October 2026 81B", "Anthropic", "2026-10-31", "81000000000.0", "Annualized run rate", "Full company", "", "",
               "Confident", "Company disclosure", "2026-11-06", "https://example.com"]


def test_revenue_rows_follow_the_schema():
    rows = parse(REVENUE, csv_text(REVENUE, [REVENUE_ROW]))
    assert rows == [REVENUE_ROW]


def test_a_bad_number_or_date_stops_the_load():
    with pytest.raises(ValueError, match="not a plain number"):
        parse(REVENUE, csv_text(REVENUE, [REVENUE_ROW[:3] + ["lots"] + REVENUE_ROW[4:]]))
    with pytest.raises(ValueError):
        parse(REVENUE, csv_text(REVENUE, [REVENUE_ROW[:2] + ["31/10/2026"] + REVENUE_ROW[3:]]))


def test_a_missing_file_stops_the_load():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(FILES[COMPANIES][0], csv_text(COMPANIES, []))
        archive.writestr(FILES[REVENUE][0], csv_text(REVENUE, []))
    with pytest.raises(ValueError, match=FILES[FUNDING][0]):
        read_zip(buffer.getvalue())


def test_a_missing_column_stops_the_load():
    with pytest.raises(ValueError, match="missing columns"):
        parse(REVENUE, "Id,Company\nx,OpenAI\n")


def test_three_tables():
    assert set(epoch_ai_companies.SCHEMAS) == {COMPANIES, REVENUE, FUNDING}
