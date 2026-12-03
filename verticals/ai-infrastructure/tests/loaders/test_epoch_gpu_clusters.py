import pytest

from loaders.sources.epoch_gpu_clusters import COLUMNS, parse

HEADER = list(COLUMNS.values())


def csv_text(*rows):
    lines = [",".join(HEADER)]
    for row in rows:
        values = {h: "" for h in HEADER}
        values.update(row)
        lines.append(",".join(values[h] for h in HEADER))
    return "\n".join(lines)


def test_anonymous_clusters_are_numbered():
    rows = parse(csv_text({"Name": "Anonymized Chinese System"}, {"Name": "Colossus"}, {"Name": "Anonymized Chinese System"}))
    assert [r[0] for r in rows] == ["Anonymized Chinese System 1", "Colossus", "Anonymized Chinese System 2"]


def test_numbers_in_exponent_form_become_plain():
    rows = parse(csv_text({"Name": "A", "Hardware Cost": "7.1e+09", "H100 equivalents": "275795.8"}))
    columns = list(COLUMNS)
    assert rows[0][columns.index("hardware_cost_usd")] == "7100000000.000000"
    assert rows[0][columns.index("h100_equivalents")] == "275795.8"


def test_text_in_a_number_stops_the_load():
    with pytest.raises(ValueError, match="not a plain number"):
        parse(csv_text({"Name": "A", "Power Capacity (MW)": "about 300"}))


def test_a_bad_date_stops_the_load():
    with pytest.raises(ValueError):
        parse(csv_text({"Name": "A", "First Operational Date": "July 2025"}))


def test_a_missing_column_stops_the_load():
    with pytest.raises(ValueError, match="missing columns"):
        parse("Name,Status\nA,Existing")
