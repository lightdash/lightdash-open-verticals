import pytest

from loaders.sources import eia_electricity
from loaders.sources.eia_electricity import check_coverage, read_sheet

SECTOR_ROW = ("", None, None, None) + sum(((s.upper(), None, None, None) for s in eia_electricity.SECTORS), ())
MEASURE_ROW = ("", None, None, None) + eia_electricity.MEASURES * 5
LABEL_ROW = eia_electricity.LEADING + ("Thousand Dollars", "Megawatthours", "Count", "Cents/kWh") * 5


def month(year, month, state, status="Final", figures=(10.5, 100.0, 7, 10.5)):
    return (year, month, state, status) + tuple(figures) * 5


def sheet(*rows):
    return [SECTOR_ROW, MEASURE_ROW, LABEL_ROW, *rows, ("For October and November 2017, ...",) + (None,) * 23]


def test_one_row_per_month_state_and_sector_and_footnotes_skipped():
    rows = read_sheet(sheet(month(2026, 9, "VA", "Preliminary", (1.5, 2.25, 3, 4.0))))
    assert len(rows) == 5
    assert rows[1] == ["2026-09-01", "VA", "Preliminary", "commercial", 1.5, 2.25, 3, 4.0]
    assert [r[3] for r in rows] == list(eia_electricity.SECTORS)


def test_blank_figures_stay_blank():
    rows = read_sheet(sheet(month(2010, 1, "AK", figures=(None, None, None, None))))
    assert rows[0][4:] == ["", "", "", ""]


def test_text_in_a_figure_stops_the_load():
    with pytest.raises(ValueError, match="not a number"):
        read_sheet(sheet(month(2010, 1, "AK", figures=(1, "(D)", 1, 1))))


def test_a_changed_heading_stops_the_load():
    with pytest.raises(ValueError, match="sectors or measures"):
        read_sheet([SECTOR_ROW, ("", None, None, None) + ("Revenue", "Sales", "Price", "Customers") * 5, LABEL_ROW,
                    month(2010, 1, "AK")])


def test_a_missing_state_or_month_stops_the_load(monkeypatch):
    monkeypatch.setattr(eia_electricity, "STATES", 2)
    full = [["2010-01-01", "AK"], ["2010-01-01", "AL"], ["2010-02-01", "AK"], ["2010-02-01", "AL"]]
    check_coverage(full)
    with pytest.raises(ValueError, match="without all 2 states"):
        check_coverage(full[:3])
    with pytest.raises(ValueError, match="gap"):
        check_coverage(full[:2] + [["2010-03-01", "AK"], ["2010-03-01", "AL"]])


def test_the_file_is_not_requested_as_a_browser(monkeypatch, tmp_path):
    from openpyxl import Workbook

    asked = {}

    def download(url, target, **kwargs):
        asked.update(url=url, kwargs=kwargs)
        book = Workbook()
        page = book.active
        page.title = eia_electricity.SHEET
        for row in sheet(month(2010, 1, "AK")):
            page.append(row)
        book.save(target)
        return target

    monkeypatch.setattr(eia_electricity, "download", download)
    rows = eia_electricity._read(tmp_path)
    assert asked == {"url": eia_electricity.URL, "kwargs": {}}  # eia.gov refuses a script with a browser User-Agent
    assert len(rows) == 5
