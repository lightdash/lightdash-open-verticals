import io
import zipfile

import pytest

from loaders.sources import epoch_ai_chips as chips

KEY = ("designer", "chip_type", "start_date")


def zipped(name, rows, columns=chips.SALES_COLUMNS):
    header = list(columns.values())
    lines = [",".join(f'"{h}"' for h in header)]
    for row in rows:
        values = {h: "" for h in header}
        values.update(row)
        lines.append(",".join(f'"{values[h]}"' for h in header))
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w") as archive:
        archive.writestr(f"folder/{name}", "\n".join(lines))
    return blob.getvalue()


def sale(**extra):
    row = {"Chip manufacturer": "Nvidia", "Chip type": "H100", "Start date": "2025-01-01", "End date": "2025-03-31",
           "Number of Units": "1000", "Compute estimate in H100e (median)": "1000.0"}
    row.update(extra)
    return row


def read(rows):
    return chips.read(zipped("timelines_by_chip.csv", rows), "timelines_by_chip.csv", chips.SALES_COLUMNS, KEY, "sales")


@pytest.fixture(autouse=True)
def small_minimum(monkeypatch):
    monkeypatch.setattr(chips, "MINIMUM_ROWS", 1)


def test_a_quarter_reads_with_its_flag():
    rows = read([sale(Incomplete="True"), sale(**{"Chip type": "B200"})])
    columns = list(chips.SALES_COLUMNS)
    assert [r[columns.index("is_incomplete")] for r in rows] == ["true", "false"]
    assert rows[0][columns.index("units")] == "1000"


def test_numbers_with_thousands_separators_and_exponents_become_plain():
    rows = read([sale(**{"Cost Estimate (USD)": "2.5e+09", "Number of Units": "1,000"})])
    columns = list(chips.SALES_COLUMNS)
    assert rows[0][columns.index("cost_usd")] == "2500000000.000000"
    assert rows[0][columns.index("units")] == "1000"


def test_a_period_that_is_not_one_quarter_stops_the_load():
    with pytest.raises(ValueError, match="not one calendar quarter"):
        read([sale(**{"End date": "2025-06-30"})])
    with pytest.raises(ValueError, match="not one calendar quarter"):
        read([sale(**{"Start date": "2025-02-01", "End date": "2025-04-30"})])


def test_a_chip_twice_in_a_quarter_stops_the_load():
    with pytest.raises(ValueError, match="repeated key"):
        read([sale(), sale()])


def test_a_short_file_stops_the_load(monkeypatch):
    monkeypatch.setattr(chips, "MINIMUM_ROWS", 5)
    with pytest.raises(ValueError, match="truncated"):
        read([sale()])


def test_a_missing_column_or_file_stops_the_load():
    with pytest.raises(ValueError, match="missing columns"):
        chips.read(zipped("timelines_by_chip.csv", [sale()], {"designer": "Chip manufacturer"}), "timelines_by_chip.csv", chips.SALES_COLUMNS, KEY, "sales")
    with pytest.raises(ValueError, match="not in the zip"):
        chips.read(zipped("other.csv", [sale()]), "timelines_by_chip.csv", chips.SALES_COLUMNS, KEY, "sales")
