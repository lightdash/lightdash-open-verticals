import csv
import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook

from loaders.sources import ashe_earnings as ashe
from tests.loaders.fakes import FakeWarehouse

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "ons"
PROV_2026 = FIX / "ashe_8_7a_2026provisional_sample.xlsx"
REVISED_2025 = FIX / "ashe_8_7a_2025revised_sample.xlsx"
PROV_2025 = FIX / "ashe_8_7a_2025provisional_sample.xlsx"
AREAS = 9  # eight real areas cut from the workbook, plus the "Not Classified" row
MEMBER_2026 = "PROV - Home Geography Table 8.7a   Annual pay - Gross 2026.xlsx"
MEMBER_2025 = "Home Geography Table 8.7a   Annual pay - Gross 2025.xlsx"
MEMBER_2025_PROV = "PROV - Home Geography Table 8.7a   Annual pay - Gross 2025.xlsx"


@pytest.fixture(autouse=True)
def small_fixtures(monkeypatch):
    """The fixtures hold four authorities and the years 2025 and 2026, not the real 300 and 2002."""
    monkeypatch.setattr(ashe, "MIN_AUTHORITIES", 4)
    monkeypatch.setattr(ashe, "FIRST_YEAR", 2025)


def _read(file=PROV_2026, member=MEMBER_2026, year=2026):
    return ashe.read_workbook(file, member, year=year)


def test_raw_columns_are_the_agreed_six():
    assert [c for c, _ in ashe.SCHEMA] == ["area_code", "area_name", "year", "measure", "value", "is_provisional"]
    assert dict(ashe.SCHEMA)["value"] == "FLOAT64"
    assert dict(ashe.SCHEMA)["is_provisional"] == "BOOL"


def test_each_area_gives_a_median_and_a_lower_quartile_row():
    rows = _read()
    assert len(rows) == AREAS * 2
    assert {r[3] for r in rows} == {"median", "lower_quartile"}
    assert {r[2] for r in rows} == {"2026"}


def test_codes_lose_the_apostrophe_and_names_lose_their_indentation():
    rows = _read()
    assert ["K02000001", "United Kingdom", "2026", "median", "34229.1", "true"] in rows
    assert ["E09000020", "Kensington and Chelsea", "2026", "lower_quartile", "33574.1", "true"] in rows
    assert ["E12000007", "London", "2026", "median", "42280.3", "true"] in rows
    assert not any("'" in r[0] or r[1] != r[1].strip() for r in rows)


def test_lower_quartile_is_the_25th_percentile_column():
    (row,) = [r for r in _read() if r[0] == "E92000001" and r[3] == "lower_quartile"]
    assert row[4] == "23000"


def test_x_markers_become_empty_never_zero():
    rows = _read()
    (hartlepool,) = [r for r in rows if r[0] == "E06000001" and r[3] == "lower_quartile"]
    (staffs,) = [r for r in rows if r[0] == "E07000196" and r[3] == "median"]
    assert hartlepool[4] == "" and staffs[4] == ""
    assert not any(r[4] in ("0", "0.0") for r in rows)


def test_the_unrelated_key_block_beside_the_table_is_ignored():
    book = load_workbook(PROV_2026)
    assert book["All"]["S7"].value == "Key"  # it is really there, to the right of the table
    text = " ".join(c for r in _read() for c in r)
    assert "Key" not in text and "CV" not in text and "Statistical" not in text


def test_footnote_rows_are_not_read_as_areas():
    names = {r[1] for r in _read()}
    assert "Not Classified" in names
    assert not any(n.startswith(("a ", "b ", "KEY", "Source")) for n in names)


def test_the_unclassified_row_has_no_code():
    (row,) = [r for r in _read() if r[1] == "Not Classified" and r[3] == "median"]
    assert row[0] == ""


def test_provisional_is_read_from_the_file_name():
    assert {r[5] for r in _read()} == {"true"}
    assert {r[5] for r in _read(REVISED_2025, MEMBER_2025, 2025)} == {"false"}
    assert {r[5] for r in _read(PROV_2025, MEMBER_2025_PROV, 2025)} == {"true"}


def test_an_old_edition_marked_revised_in_its_file_name_is_not_provisional():
    member = "REVISED - Home Geography Table 8.7a   Annual pay - Gross 2026.xlsx"
    assert {r[5] for r in _read(member=member)} == {"false"}


# guards

def _altered(tmp_path, cell, value, source=PROV_2026, sheet="All"):
    book = load_workbook(source)
    book[sheet][cell] = value
    target = tmp_path / "altered.xlsx"
    book.save(target)
    return target


def test_an_altered_header_cell_raises_naming_sheet_and_cell(tmp_path):
    with pytest.raises(ValueError, match=r"All: expected 'Median' at D5, found 'Mean'"):
        _read(_altered(tmp_path, "D5", "Mean"))


def test_the_25th_percentile_header_is_checked(tmp_path):
    with pytest.raises(ValueError, match=r"All: expected '25' at J5, found '30'"):
        _read(_altered(tmp_path, "J5", 30))


def test_the_title_is_checked(tmp_path):
    with pytest.raises(ValueError, match=r"All: expected the title in A1 to name Table 8.7a, annual gross pay for all employee jobs"):
        _read(_altered(tmp_path, "A1", "Table 8.5a   Hourly pay - Gross (£) - For all employee jobs"))


def test_the_title_wording_of_each_known_edition_is_accepted():
    ashe.check_title([["Table 8.7a Annual pay - Gross", "", "For all employee jobs(a): United Kingdom"]], where="All")
    ashe.check_title([["Table 8 .7a   Annual pay - Gross (£) - For all employee jobsa: United Kingdom 2026"]], where="All")


def test_a_missing_all_sheet_raises(tmp_path):
    book = load_workbook(PROV_2026)
    book["All"].title = "Everyone"
    target = tmp_path / "renamed.xlsx"
    book.save(target)
    with pytest.raises(ValueError, match="no sheet 'All'"):
        _read(target)


def test_the_file_name_year_must_match_the_edition_year():
    with pytest.raises(ValueError, match="2025.*2026"):
        _read(member=MEMBER_2025)


def test_a_value_in_the_column_beside_the_table_raises_naming_the_row(tmp_path):
    with pytest.raises(ValueError, match=r"All row 6: a value in column R"):
        _read(_altered(tmp_path, "R6", 5))


def test_a_data_row_after_the_footnotes_raises(tmp_path):
    book = load_workbook(PROV_2026)
    ws = book["All"]
    ws["A407"], ws["B407"], ws["D407"] = "Late Area", "'E06000099", 1000
    target = tmp_path / "late.xlsx"
    book.save(target)
    with pytest.raises(ValueError, match="All row 407.*after the footnotes"):
        _read(target)


def test_a_text_value_raises_naming_the_row(tmp_path):
    with pytest.raises(ValueError, match=r"All D6: 'n/a' is not a plain number"):
        _read(_altered(tmp_path, "D6", "n/a"))


def test_a_row_with_numbers_but_no_name_raises(tmp_path):
    with pytest.raises(ValueError, match="All row 6: no area name"):
        _read(_altered(tmp_path, "A6", None))


def test_a_gap_in_the_years_raises():
    rows = [["E1", "One", str(y), "median", "1", "false"] for y in (2007, 2008, 2010)]
    with pytest.raises(ValueError, match="gap.*2008.*2010"):
        ashe.check_years(rows, released="2026-10-22")


def test_stale_data_raises_naming_both():
    rows = [["E1", "One", str(y), "median", "1", "false"] for y in range(2025, 2026)]
    with pytest.raises(ValueError, match=r"newest year 2025.*2027-10-22"):
        ashe.check_years(rows, released="2027-10-22")


def test_the_year_of_the_release_or_the_one_before_is_accepted():
    rows = [["E1", "One", str(y), "median", "1", "false"] for y in range(2025, 2027)]
    ashe.check_years(rows, released="2026-10-22")


# choosing editions

SLUGS = ["2026provisional", "2025revised", "2025provisional", "2016revised", "2016",
         "2011revisedbasedonsoc2010", "2011", "2006consistentw_007methodology", "2006consistentw_005methodology", "2005"]


def test_editions_are_ranked_per_year_by_slug_revised_then_plain_then_provisional():
    assert ashe.rank_editions(SLUGS) == {
        2026: ["2026provisional"], 2025: ["2025revised", "2025provisional"], 2016: ["2016revised", "2016"],
        2011: ["2011revisedbasedonsoc2010", "2011"],
        2006: ["2006consistentw_007methodology", "2006consistentw_005methodology"], 2005: ["2005"]}


def test_the_ranking_does_not_depend_on_listing_order():
    assert ashe.rank_editions(["2025provisional", "2025revised"])[2025] == ["2025revised", "2025provisional"]


def test_a_slug_without_a_year_raises():
    with pytest.raises(ValueError, match="current"):
        ashe.rank_editions(["current"])


# the zip

def _zip(path, member, source):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Home Geography Table 8.7b   Annual pay - Gross 2026 CV.xlsx", b"not read")
        z.writestr(member, source.read_bytes())
    return path


def test_the_8_7a_workbook_is_found_among_the_other_tables(tmp_path):
    zip_file = _zip(tmp_path / "a.zip", MEMBER_2026, PROV_2026)
    file, member = ashe.extract_table(zip_file, tmp_path / "out", "2026provisional")
    assert member == MEMBER_2026 and file.suffix == ".xlsx" and file.exists()


def test_a_member_in_a_subfolder_is_found_and_kept_inside_the_target(tmp_path):
    zip_file = _zip(tmp_path / "a.zip", "../For Publishing/" + MEMBER_2025, REVISED_2025)
    file, member = ashe.extract_table(zip_file, tmp_path / "out", "2025revised")
    assert member == MEMBER_2025
    assert (tmp_path / "out") in file.parents


def test_a_zip_without_table_8_7a_raises(tmp_path):
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as z:
        z.writestr("Home Geography Table 8.1a   Weekly pay - Gross 2026.xlsx", b"x")
    with pytest.raises(LookupError, match="Table 8.7a workbook in the 2026provisional"):
        ashe.extract_table(tmp_path / "a.zip", tmp_path / "out", "2026provisional")


# load

class Remote:
    """Stand in for the ONS pages: which editions exist, and which zip each serves."""

    def __init__(self, monkeypatch, tmp_path, editions, zip_names=None):
        self.requested, self.downloaded = [], []
        self.zip_names = zip_names or {}
        self.zips = {}
        for slug, member, source in editions:
            self.zips[slug] = _zip(tmp_path / f"{slug}.zip", member, source)
        monkeypatch.setattr(ashe.ons, "edition_uris", lambda path: [f"{ashe.DATASET}/{s}" for s, _, _ in editions])
        monkeypatch.setattr(ashe.ons, "release_date", lambda path: "2026-10-22")
        monkeypatch.setattr(ashe.ons, "edition_file_url", self.file_url)
        monkeypatch.setattr(ashe.http, "download", self.download)

    def file_url(self, uri, *, suffix=".xlsx"):
        assert suffix == ".zip"
        self.requested.append(uri.rsplit("/", 1)[1])
        slug = uri.rsplit("/", 1)[1]
        return f"https://example.test/{slug}/{self.zip_names.get(slug, slug + '.zip')}"

    def download(self, url, target, **kwargs):
        slug = url.split("/")[-2]
        self.downloaded.append(slug)
        target.write_bytes(self.zips[slug].read_bytes())
        return target


EDITIONS = [("2026provisional", MEMBER_2026, PROV_2026), ("2025revised", MEMBER_2025, REVISED_2025),
            ("2025provisional", MEMBER_2025_PROV, PROV_2025)]


def test_load_keeps_the_revised_edition_for_a_year_and_never_fetches_the_provisional_one(monkeypatch, tmp_path):
    remote = Remote(monkeypatch, tmp_path, EDITIONS)
    wh = FakeWarehouse()
    assert ashe.load(wh, tmp_path / "work") == {"ashe_earnings": AREAS * 2 * 2}
    assert remote.downloaded == ["2026provisional", "2025revised"]
    rows = wh.tables["ashe_earnings"]
    uk = {(r[2], r[3]): (r[4], r[5]) for r in rows if r[0] == "K02000001"}
    assert uk[("2026", "median")] == ("34229.1", "true")
    assert uk[("2025", "median")] == ("32856.6", "false")  # the revised figure, not the provisional 32890


def test_load_checks_each_files_year_against_its_edition(monkeypatch, tmp_path):
    Remote(monkeypatch, tmp_path, [("2026provisional", MEMBER_2025, REVISED_2025)])
    with pytest.raises(ValueError, match="2025.*2026"):
        ashe.load(FakeWarehouse(), tmp_path / "work")


def test_nothing_is_replaced_if_an_edition_cannot_be_read(monkeypatch, tmp_path):
    remote = Remote(monkeypatch, tmp_path, EDITIONS[:2])
    good = remote.download

    def download(url, target, **kwargs):
        if "/2025revised/" in url:
            raise IOError("cut short")
        return good(url, target)

    monkeypatch.setattr(ashe.http, "download", download)
    wh = FakeWarehouse()
    with pytest.raises(IOError):
        ashe.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_load_raises_when_the_newest_year_is_stale(monkeypatch, tmp_path):
    Remote(monkeypatch, tmp_path, EDITIONS[1:2])
    monkeypatch.setattr(ashe.ons, "release_date", lambda path: "2027-10-22")
    with pytest.raises(ValueError, match="newest year 2025"):
        ashe.load(FakeWarehouse(), tmp_path / "work")


def test_edition_is_the_newest_slug(monkeypatch):
    monkeypatch.setattr(ashe.ons, "edition_uris", lambda path: [f"{ashe.DATASET}/{s}" for s in SLUGS])
    assert ashe.edition() == "2026provisional"


def test_the_module_docstring_names_the_percentile_and_the_edition_rules():
    assert "25th percentile" in ashe.__doc__ and "revised" in ashe.__doc__


# fix round 1

def test_status_comes_from_the_workbook_name_and_the_slug_is_only_a_fallback():
    assert ashe.is_provisional("PROV - Home Geography Table 8.7a   Annual pay - Gross 2016.xls", "2016revised")
    assert not ashe.is_provisional("REVISED - Home Geography Table 8.7a   Annual pay - Gross 2011.xls", "2011provisional")
    assert not ashe.is_provisional("Home Geography Table 8.7a   Annual pay - Gross 2016.xls", "2016")
    assert ashe.is_provisional("Home Geography Table 8.7a   Annual pay - Gross 2016.xls", "2016provisional")


def _member(prefix, year):
    return f"{prefix}Home Geography Table 8.7a   Annual pay - Gross {year}.xlsx"


def test_provisional_listed_first_does_not_change_the_choice(monkeypatch, tmp_path):
    remote = Remote(monkeypatch, tmp_path, [("2025provisional", MEMBER_2025_PROV, PROV_2025), ("2025revised", MEMBER_2025, REVISED_2025)])
    wh = FakeWarehouse()
    ashe.load(wh, tmp_path / "work")
    assert remote.downloaded == ["2025revised"]
    assert {(r[2], r[5]) for r in wh.tables["ashe_earnings"]} == {("2025", "false")}


def test_the_workbook_beats_the_slug_when_they_disagree(monkeypatch, tmp_path, capsys):
    """The better-ranked slug holds a provisional workbook, so the next slug is read and its revised workbook wins."""
    monkeypatch.setattr(ashe, "FIRST_YEAR", 2011)
    remote = Remote(monkeypatch, tmp_path, [
        ("2011revisedbasedonsoc2010", _member("PROV - ", 2011), PROV_2025),
        ("2011", _member("REVISED - ", 2011), REVISED_2025)])
    monkeypatch.setattr(ashe.ons, "release_date", lambda path: "2012-10-22")
    wh = FakeWarehouse()
    ashe.load(wh, tmp_path / "work")
    assert remote.downloaded == ["2011revisedbasedonsoc2010", "2011"]
    assert {r[5] for r in wh.tables["ashe_earnings"]} == {"false"}
    assert "2011: 2011 (revised)" in capsys.readouterr().out


def test_a_year_with_only_a_provisional_workbook_keeps_it_flagged(monkeypatch, tmp_path, capsys):
    Remote(monkeypatch, tmp_path, [("2026provisional", MEMBER_2026, PROV_2026)])
    monkeypatch.setattr(ashe, "FIRST_YEAR", 2026)
    ashe.load(FakeWarehouse(), tmp_path / "work")
    assert "2026: 2026provisional (provisional)" in capsys.readouterr().out


def test_load_prints_the_edition_chosen_for_each_year(monkeypatch, tmp_path, capsys):
    Remote(monkeypatch, tmp_path, EDITIONS)
    ashe.load(FakeWarehouse(), tmp_path / "work")
    out = capsys.readouterr().out
    assert "2026: 2026provisional (provisional)" in out and "2025: 2025revised (revised)" in out


def test_losing_the_oldest_edition_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(ashe, "FIRST_YEAR", 2002)
    Remote(monkeypatch, tmp_path, EDITIONS[:2])
    with pytest.raises(ValueError, match="series should start at 2002 but starts at 2025"):
        ashe.load(FakeWarehouse(), tmp_path / "work")


def test_the_real_first_year_is_the_earliest_edition_the_publisher_lists():
    import importlib
    assert importlib.reload(ashe).FIRST_YEAR == 2002


def test_a_repeated_area_in_a_workbook_raises_naming_the_key(monkeypatch, tmp_path):
    book = load_workbook(PROV_2026)
    ws = book["All"]
    ws["A7"], ws["B7"], ws["D7"] = ws["A6"].value, ws["B6"].value, 1
    dup = tmp_path / "dup.xlsx"
    book.save(dup)
    Remote(monkeypatch, tmp_path, [("2026provisional", MEMBER_2026, dup)])
    monkeypatch.setattr(ashe, "FIRST_YEAR", 2026)
    with pytest.raises(ValueError, match=r"repeated key.*K02000001.*United Kingdom.*2026.*median"):
        ashe.load(FakeWarehouse(), tmp_path / "work")


def test_too_few_local_authorities_raises_naming_sheet_and_year(monkeypatch):
    monkeypatch.setattr(ashe, "MIN_AUTHORITIES", 300)
    with pytest.raises(ValueError, match=r"All 2026: only 4 local authority rows, expected at least 300"):
        _read()


def test_old_numeric_codes_count_as_authorities_before_2012(tmp_path):
    book = load_workbook(PROV_2026)
    ws = book["All"]
    for number, row in enumerate([12, 131, 215, 345], start=101):  # Hartlepool, South Staffordshire, Kensington and Chelsea, Anglesey
        ws.cell(row, 2).value = number
    target = tmp_path / "old.xlsx"
    book.save(target)
    rows = _read(target)
    assert len(rows) == AREAS * 2 and ["101", "Hartlepool UA", "2026", "median", "30307.3", "true"] in rows


@pytest.mark.parametrize("bad", ["nan", "inf", "1e5"])
def test_nan_inf_and_exponent_values_raise_naming_the_cell(tmp_path, bad):
    with pytest.raises(ValueError, match=rf"All J6: '{bad}' is not a plain number"):
        _read(_altered(tmp_path, "J6", bad))


def test_docstring_says_which_rows_have_no_code():
    doc = " ".join(ashe.__doc__.split())
    assert "16 aggregate rows" in doc and "Not Classified" in doc and "17 rows a year" in doc


# (the real members end .xls; the fixture workbook is an .xlsx, so the tests keep .xlsx names)
# the real editions the landing page lists for these years (read from the live landing JSON on 2026-11-26),
# with the file name inside each real zip, and the name of the zip itself

REAL_2011 = [
    # a slug that says "revised", whose zip is named "provisional" but holds a REVISED workbook
    ("2011revisedbasedonsoc2010", "2011-provisional-table-8.zip", _member("REVISED - ", 2011)),
    ("2011", "2011provisionaltable81.zip", _member("PROV - ", 2011)),
]
REAL_2016 = [
    ("2016revised", "table82016revised.zip", _member("", 2016)),
    ("2016", "table82016provisional.zip", _member("PROV - ", 2016)),
]


@pytest.mark.parametrize("year, real, chosen, downloads", [
    (2011, REAL_2011, "2011revisedbasedonsoc2010", ["2011revisedbasedonsoc2010"]),
    (2016, REAL_2016, "2016revised", ["2016revised"]),
])
@pytest.mark.parametrize("reverse", [False, True], ids=["listed as published", "listed in reverse"])
def test_the_full_real_edition_sets_for_2011_and_2016(monkeypatch, tmp_path, capsys, year, real, chosen, downloads, reverse):
    monkeypatch.setattr(ashe, "FIRST_YEAR", year)
    listed = list(reversed(real)) if reverse else real
    remote = Remote(monkeypatch, tmp_path, [(slug, member, REVISED_2025) for slug, _, member in listed],
                    zip_names={slug: zip_name for slug, zip_name, _ in listed})
    monkeypatch.setattr(ashe.ons, "release_date", lambda path: f"{year + 1}-10-22")
    wh = FakeWarehouse()
    ashe.load(wh, tmp_path / "work")
    assert remote.downloaded == downloads
    assert {r[5] for r in wh.tables["ashe_earnings"]} == {"false"}
    assert f"{year}: {chosen} (revised)" in capsys.readouterr().out


def test_2011_the_provisional_named_zip_does_not_make_its_revised_workbook_provisional():
    assert not ashe.is_provisional(REAL_2011[0][2], REAL_2011[0][0])
    assert ashe.is_provisional(REAL_2011[1][2], REAL_2011[1][0])
