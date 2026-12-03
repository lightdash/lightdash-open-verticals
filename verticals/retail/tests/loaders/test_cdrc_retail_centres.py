import pytest

from loaders.sources import cdrc_retail_centres as cdrc
from loaders.sources.cdrc_retail_centres import FILES, check_known_centres, read

SCHEMA = [("rc_id", "STRING"), ("units", "INT64"), ("share", "FLOAT64")]


def write(tmp_path, text):
    path = tmp_path / "f.csv"
    path.write_text(text)
    return path


def test_reads_rows_after_the_header(tmp_path):
    rows = read(write(tmp_path, "rc_id,units,share\nRC_1,3,0.5\nRC_2,,\n"), SCHEMA, key=(0,), expected=2)
    assert rows == [["RC_1", "3", "0.5"], ["RC_2", "", ""]]


def test_a_wrong_header_fails(tmp_path):
    with pytest.raises(ValueError, match="unexpected header"):
        read(write(tmp_path, "id,units,share\nRC_1,3,0.5\n"), SCHEMA, key=(0,), expected=1)


def test_a_short_file_fails(tmp_path):
    with pytest.raises(ValueError, match="1 rows, expected 2"):
        read(write(tmp_path, "rc_id,units,share\nRC_1,3,0.5\n"), SCHEMA, key=(0,), expected=2)


def test_a_repeated_centre_fails(tmp_path):
    with pytest.raises(ValueError, match="repeated key"):
        read(write(tmp_path, "rc_id,units,share\nRC_1,3,0.5\nRC_1,4,0.5\n"), SCHEMA, key=(0,), expected=2)


def test_a_number_in_exponent_form_fails(tmp_path):
    with pytest.raises(ValueError, match="not a plain number"):
        read(write(tmp_path, "rc_id,units,share\nRC_1,3,1e-05\n"), SCHEMA, key=(0,), expected=1)


def test_an_unknown_centre_fails():
    with pytest.raises(ValueError, match="cdrc_indicators: 1 retail centre ids"):
        check_known_centres([["RC_1"]], {"cdrc_indicators": [["RC_1"], ["RC_9"]]})


def test_the_committed_files_pass_their_guards():
    """The vendored files in data/cdrc are what the weekly job loads, so they must pass the loader's own checks."""
    tables = {table: read(cdrc.DATA / file, schema, key=key, expected=expected) for file, table, schema, key, expected in FILES}
    check_known_centres(tables["cdrc_retail_centres"], {t: tables[t] for t in ("cdrc_typology", "cdrc_indicators", "cdrc_output_area_lookup")})
    regions = {row[4] for row in tables["cdrc_retail_centres"]}
    assert "Yorkshire and The Humber" in regions and "Northern Ireland" in regions
