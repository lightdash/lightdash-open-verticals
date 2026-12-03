import csv
import zipfile
from datetime import datetime
from xml.sax.saxutils import escape

import pytest
from openpyxl import Workbook

from loaders import sheets

ROWS = [
    ["Title", None, None],
    ["Code", "Name", 2025],
    ["E06000001", "Hartlepool", 1234.5],
    ["E06000002", "Middlesbrough", 7],
]


def _write_xlsx(path):
    book = Workbook()
    book.active.title = "Notes"
    sheet = book.create_sheet("Table 1")
    for row in ROWS:
        sheet.append(row)
    sheet["D1"] = datetime(2026, 10, 1)
    book.save(path)


def _write_ods(path):
    def cell(value):
        if value is None:
            return "<table:table-cell/>"
        if isinstance(value, (int, float)):
            return f'<table:table-cell office:value-type="float" office:value="{value}"><text:p>{value}</text:p></table:table-cell>'
        return f'<table:table-cell office:value-type="string"><text:p>{escape(value)}</text:p></table:table-cell>'

    body = "".join("<table:table-row>" + "".join(cell(v) for v in row) + "</table:table-row>" for row in ROWS)
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.2">'
        f'<office:body><office:spreadsheet><table:table table:name="Table 1">{body}</table:table>'
        "</office:spreadsheet></office:body></office:document-content>"
    )
    manifest = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
        '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>'
        '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>'
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/manifest.xml", manifest)
        z.writestr("content.xml", content)


def test_read_sheet_reads_xlsx_by_sheet_name(tmp_path):
    _write_xlsx(tmp_path / "a.xlsx")
    rows = sheets.read_sheet(tmp_path / "a.xlsx", "Table 1")
    assert rows[1][:3] == ["Code", "Name", 2025]
    assert rows[2][:3] == ["E06000001", "Hartlepool", 1234.5]
    assert sheets.clean(rows[0][3]) == "2026-10-01"


def test_read_sheet_reads_ods_by_sheet_name(tmp_path):
    _write_ods(tmp_path / "a.ods")
    rows = sheets.read_sheet(tmp_path / "a.ods", "Table 1")
    assert rows[1][:2] == ["Code", "Name"]
    assert rows[3][:2] == ["E06000002", "Middlesbrough"]
    assert sheets.clean(rows[3][2]) == "7"


def test_read_sheet_names_the_missing_sheet_and_the_ones_present(tmp_path):
    _write_xlsx(tmp_path / "a.xlsx")
    with pytest.raises(ValueError, match=r"'Table 9'.*Notes.*Table 1"):
        sheets.read_sheet(tmp_path / "a.xlsx", "Table 9")


@pytest.mark.parametrize("marker", ["[x]", "[c]", "[z]", "[u]", "..", ":", "", "   ", None])
def test_clean_blanks_every_missing_marker(marker):
    assert sheets.clean(marker) == ""


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("2025-26 [p] [note 19]", "2025-26"),
        ("1,234 [r]", "1234"),
        ("Year ending Sep 2025 [note 3]", "Year ending Sep 2025"),
        (" All Lower Quartile (£) ", "All Lower Quartile (£)"),
        ("E06000001", "E06000001"),
        (7, "7"),
        (7.0, "7"),
        (785.409257727644, "785.409257727644"),
        (-0.5, "-0.5"),
        (datetime(2026, 10, 1), "2026-10-01"),
        ("[p]", ""),
    ],
)
def test_clean_strips_notes_and_formats_values(raw, expected):
    assert sheets.clean(raw) == expected


def test_expect_passes_when_the_cell_matches_ignoring_spacing():
    sheets.expect([[], ["Code", " Name"]], 1, 1, "Name", where="Table 1")


def test_expect_raises_naming_the_sheet_the_cell_and_what_was_found():
    with pytest.raises(ValueError) as error:
        sheets.expect([["Code", "Nom"]], 0, 1, "Name", where="Table 1")
    message = str(error.value)
    assert "Table 1" in message and "B1" in message and "'Name'" in message and "'Nom'" in message


def test_expect_raises_when_the_cell_is_outside_the_sheet():
    with pytest.raises(ValueError, match="Table 1.*C5"):
        sheets.expect([["a"]], 4, 2, "x", where="Table 1")


WIDE = [
    ["Title", "", "", ""],
    ["Code", "Name", "2024", "2025", "2026"],
    ["E1", "One", "1", "[x]", "3 [p]"],
    ["E2", "Two", 4, 5.0, 6],
]
YEAR = r"\d{4}"


def _unpivot(rows, **kw):
    kw.setdefault("header_row", 1)
    kw.setdefault("id_cols", [0, 1])
    kw.setdefault("period", YEAR)
    return list(sheets.unpivot(rows, value_name="v", period_name="year", **kw))


def test_unpivot_yields_data_rows_only_one_per_id_and_period():
    assert _unpivot(WIDE) == [
        ["E1", "One", "2024", "1"],
        ["E1", "One", "2025", ""],
        ["E1", "One", "2026", "3"],
        ["E2", "Two", "2024", "4"],
        ["E2", "Two", "2025", "5"],
        ["E2", "Two", "2026", "6"],
    ]


def test_unpivot_picks_up_a_trailing_new_period_column():
    wider = [WIDE[0], WIDE[1] + ["2027"], WIDE[2] + ["9"], WIDE[3] + ["10"]]
    out = _unpivot(wider)
    assert ["E1", "One", "2027", "9"] in out and ["E2", "Two", "2027", "10"] in out


def test_unpivot_ignores_blank_header_columns_and_blank_rows():
    rows = [["Code", "2024", ""], ["E1", "1", "junk"], ["", "", ""], ["E2", "2"]]
    assert _unpivot(rows, header_row=0, id_cols=[0]) == [["E1", "2024", "1"], ["E2", "2024", "2"]]


@pytest.mark.parametrize("extra", ["Notes", "5-Year Average"])
def test_unpivot_raises_naming_a_trailing_header_that_is_not_a_period(extra):
    wider = [WIDE[0], WIDE[1] + [extra], WIDE[2] + ["x"], WIDE[3] + ["y"]]
    with pytest.raises(ValueError, match=extra):
        _unpivot(wider)


def test_unpivot_skips_a_non_period_header_the_caller_lists_as_ignored():
    wider = [WIDE[0], WIDE[1] + ["5-Year Average"], WIDE[2] + ["x"], WIDE[3] + ["y"]]
    out = _unpivot(wider, ignore=["5-Year Average"])
    assert len(out) == 6 and all(row[2] != "5-Year Average" for row in out)


def test_unpivot_matches_periods_on_the_cleaned_header():
    rows = [["Code", "2024 [note 1]"], ["E1", "1"]]
    assert _unpivot(rows, header_row=0, id_cols=[0]) == [["E1", "2024", "1"]]


def test_unpivot_raises_on_duplicate_periods_after_note_stripping():
    rows = [["Code", "2025 [p]", "2025"], ["E1", "1", "2"]]
    with pytest.raises(ValueError, match="2025"):
        _unpivot(rows, header_row=0, id_cols=[0])


def test_unpivot_raises_on_a_footnote_row_passed_in_by_mistake():
    rows = WIDE + [["Source: ONS", "", "", "", ""]]
    with pytest.raises(ValueError, match="Source: ONS"):
        _unpivot(rows)


def test_unpivot_keeps_a_real_row_whose_values_are_all_suppressed():
    rows = WIDE + [["E3", "Three", "[x]", "[x]", "[x]"]]
    assert ["E3", "Three", "2024", ""] in _unpivot(rows)


def test_write_csv_writes_rows_and_returns_the_target(tmp_path):
    target = sheets.write_csv([["a", "b,c"], ["1", ""]], tmp_path / "out" / "x.csv")
    assert target == tmp_path / "out" / "x.csv"
    with target.open(newline="", encoding="utf-8") as handle:
        assert list(csv.reader(handle)) == [["a", "b,c"], ["1", ""]]


def test_expect_rejects_negative_positions():
    with pytest.raises(ValueError, match="negative"):
        sheets.expect([["a"]], -1, 0, "a", where="Table 1")
    with pytest.raises(ValueError, match="negative"):
        sheets.expect([["a"]], 0, -1, "a", where="Table 1")


def test_expect_compares_cleaned_text_on_both_sides():
    sheets.expect([["2025-26 [p]"]], 0, 0, "2025-26 [note 1]", where="Table 1")


def test_expect_prefix_passes_when_the_cell_starts_with_the_text():
    sheets.expect_prefix([["Table 5a - Median house price, 1997 to 2025"]], 0, 0, "Table 5a - Median house price", where="5a")


def test_expect_prefix_raises_naming_the_sheet_and_cell():
    with pytest.raises(ValueError, match=r"5a: expected text starting 'Table 5a' at A1, found 'Table 6a - Lower'"):
        sheets.expect_prefix([["Table 6a - Lower"]], 0, 0, "Table 5a", where="5a")


def test_read_workbook_returns_every_sheet_in_file_order(tmp_path):
    _write_xlsx(tmp_path / "a.xlsx")
    book = sheets.read_workbook(tmp_path / "a.xlsx")
    assert list(book) == ["Notes", "Table 1"]
    assert book["Table 1"] == sheets.read_sheet(tmp_path / "a.xlsx", "Table 1")
