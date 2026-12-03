"""Registers of Scotland prices and Scottish new build starts and completions."""

import csv
import io

import pytest

from loaders.sources import ros_house_prices as ros
from loaders.sources import scot_new_build as nb
from tests.loaders.fakes import FakeWarehouse

COUNCILS = [f"S120000{n:02d}" for n in range(1, 33)]


def _ros_text(years=(2004, 2005), drop=None, scotland_extra=0):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(ros.HEADER)
    writer.writerow(["S01006506", "Culter - 01", "2011 Data Zones", "2004", "Count", "Number of sales", "48",
                     "Number of sales"])
    for year in years:
        for code in COUNCILS:
            if (code, year) == drop:
                continue
            writer.writerow([code, f"Council {code}", "Council Areas", year, "Count", "Number of sales", "100",
                             "Number of sales"])
            writer.writerow([code, f"Council {code}", "Council Areas", year, "Mean", "Pounds (GBP)", "150000.5",
                             "Price - Mean"])
        writer.writerow(["S92000003", "Scotland", "Country", year, "Count", "Number of sales",
                         str(3200 + scotland_extra), "Number of sales"])
    return out.getvalue()


def test_ros_keeps_councils_and_scotland_only_with_plain_measure_names():
    rows = ros.parse(io.StringIO(_ros_text()))
    ros.check(rows)
    assert {r[2] for r in rows} == {"council", "country"}
    assert {r[4] for r in rows} == {"sales", "mean_price"}
    assert rows[0] == ["S12000001", "Council S12000001", "council", "2004", "sales", "100"]


def test_ros_councils_must_add_up_to_scotland():
    rows = ros.parse(io.StringIO(_ros_text(scotland_extra=1)))
    with pytest.raises(ValueError, match="councils' sales add up to 3,200, Scotland's are 3,201"):
        ros.check(rows)


def test_ros_a_missing_council_raises():
    rows = ros.parse(io.StringIO(_ros_text(drop=("S12000005", 2005))))
    with pytest.raises(ValueError, match="2005: 31 council areas"):
        ros.check(rows)


def test_ros_a_gap_in_the_years_raises():
    rows = ros.parse(io.StringIO(_ros_text(years=(2004, 2006))))
    with pytest.raises(ValueError, match="gap in the years"):
        ros.check(rows)


def test_ros_an_unknown_measurement_raises():
    text = _ros_text().replace("Mean,Pounds (GBP)", "Mode,Pounds (GBP)", 1)
    with pytest.raises(ValueError, match="unknown measurement 'Mode'"):
        ros.parse(io.StringIO(text))


def test_ros_load_writes_a_header_and_skips_it(monkeypatch, tmp_path):
    monkeypatch.setattr(ros.portals, "scot_page", lambda slug: "")
    monkeypatch.setattr(ros.portals, "scot_download_url", lambda page, slug: "https://example/x.csv")

    def download(url, target, **kwargs):
        target.write_text(_ros_text(), encoding="utf-8")
        return target

    monkeypatch.setattr(ros.http, "download", download)
    warehouse = FakeWarehouse()
    assert ros.load(warehouse, tmp_path) == {"ros_house_prices": 130}


def _nb_text(quarters=("1996-Q3", "1996-Q4"), extra=0):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(nb.HEADER)
    writer.writerow(["S08000015", "Ayrshire and Arran", "Health Board Areas", "1996-Q3", "Count", "Dwellings", "400",
                     "All", "Completions"])
    for quarter in quarters:
        for code in COUNCILS:
            writer.writerow([code, "x", "Council Areas", quarter, "Count", "Dwellings", "10", "All", "Completions"])
            writer.writerow([code, "x", "Council Areas", quarter, "Count", "Dwellings", "2", "Housing Association",
                             "Approvals"])
        writer.writerow(["S92000003", "Scotland", "Country", quarter, "Count", "Dwellings", str(320 + extra), "All",
                         "Completions"])
    return out.getvalue()


def test_new_build_quarters_become_dates_and_names_become_plain():
    rows = nb.parse(_nb_text())
    nb.check(rows)
    assert rows[0] == ["S12000001", "x", "council", "1996-07-01", "all", "completions", "10"]
    assert {(r[4], r[5]) for r in rows} == {("all", "completions"), ("housing_association", "approvals")}


def test_new_build_councils_must_add_up_to_scotland():
    with pytest.raises(ValueError, match="councils add up to 320, Scotland is 321"):
        nb.check(nb.parse(_nb_text(extra=1)))


def test_new_build_must_start_in_1996_q3_without_a_gap():
    with pytest.raises(ValueError, match="gap in the quarters"):
        nb.check(nb.parse(_nb_text(quarters=("1996-Q3", "1997-Q1"))))
    with pytest.raises(ValueError, match="should start at 1996-Q3"):
        nb.check(nb.parse(_nb_text(quarters=("1996-Q4",))))


@pytest.mark.parametrize("label, start", [("2024-Q1", "2024-01-01"), ("2024-Q4", "2024-10-01")])
def test_quarter_start(label, start):
    assert nb.quarter_start(label).isoformat() == start


def test_a_blank_count_raises():
    text = _nb_text().replace(",10,All", ",,All", 1)
    with pytest.raises(ValueError, match="'' is not a whole number"):
        nb.parse(text)
