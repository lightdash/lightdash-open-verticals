"""Welsh Government new dwellings started and completed, from StatsWales."""

import csv
import io
from datetime import date

import pytest

from loaders.sources import wales_new_dwellings as wnd
from tests.loaders.fakes import FakeWarehouse


def _quarters(first=(1996, 1), last=(2026, 1)):
    """Financial-year quarter labels, skipping the pandemic gap."""
    out = []
    for year in range(first[0], last[0] + 1):
        for quarter in range(1, 5):
            if (year, quarter) < first or (year, quarter) > last or year in (2020, 2021):
                continue
            out.append(f"Q{quarter} {year}-{(year + 1) % 100:02d}")
    return out


def _text(dataset, quarters=None, drop=None, wales_extra=0, value=2):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(wnd.HEADERS[dataset])
    verb = wnd.VERBS[dataset]
    bedrooms = ["Total"] if dataset == wnd.COMPLETIONS else []
    for period in quarters or _quarters():
        total = 0
        for name in wnd.COUNCILS:
            if (name, period) == drop:
                continue
            writer.writerow([value, f"Total new dwellings {verb}", period, name, "Total", *bedrooms, ""])
            writer.writerow([1, f"Total new dwellings {verb}", period, name, "Houses", *bedrooms, ""])
            total += value
        writer.writerow([total + wales_extra, f"Total new dwellings {verb}", period, "Wales", "Total", *bedrooms,
                         "Total"])
        writer.writerow([5, f"Total new dwellings {verb}", period, "North Wales", "Total", *bedrooms, ""])
    writer.writerow([99, f"Total new dwellings {verb}", "2025-26", "Wales", "Total", *bedrooms, "Total"])
    return out.getvalue()


def _rows(**kwargs):
    return wnd.parse(_text(wnd.STARTS, **kwargs), wnd.STARTS) + wnd.parse(_text(wnd.COMPLETIONS, **kwargs),
                                                                         wnd.COMPLETIONS)


@pytest.mark.parametrize(
    "period, start",
    [("Q1 2026-27", date(2026, 4, 1)), ("Q3 2026-27", date(2026, 10, 1)), ("Q4 2026-27", date(2027, 1, 1)),
     ("2025-26", None)],
)
def test_financial_quarters_become_calendar_quarters(period, start):
    assert wnd.quarter_start(period) == start


def test_keeps_councils_and_wales_quarters_only():
    rows = _rows()
    wnd.check(rows)
    assert {r[2] for r in rows} == {"local_authority", "country"}
    assert {r[5] for r in rows} == {"starts", "completions"}
    assert ["W06000015", "Cardiff", "local_authority", "1996-04-01", "all", "starts", 2] in rows
    assert not any(r[1] == "North Wales" for r in rows)


def test_councils_must_add_up_to_wales():
    with pytest.raises(ValueError, match="councils add up to 44, Wales is 45"):
        wnd.check(_rows(wales_extra=1))


def test_a_missing_council_raises():
    with pytest.raises(ValueError, match="21 councils, expected 22"):
        wnd.check(_rows(drop=("Cardiff", "Q2 2010-11")))


def test_a_gap_other_than_the_pandemic_raises():
    quarters = [q for q in _quarters() if q != "Q2 2010-11"]
    with pytest.raises(ValueError, match="quarters missing"):
        wnd.check(_rows(quarters=quarters))


def test_an_unknown_area_raises():
    text = _text(wnd.STARTS).replace(",Cardiff,", ",Atlantis,", 1)
    with pytest.raises(ValueError, match="unknown area 'Atlantis'"):
        wnd.parse(text, wnd.STARTS)


def test_load_writes_a_header_and_skips_it(monkeypatch, tmp_path):
    def download(url, target, **kwargs):
        dataset = wnd.STARTS if wnd.STARTS in url else wnd.COMPLETIONS
        target.write_text(_text(dataset, quarters=_quarters(last=(1996, 2))), encoding="utf-8")
        return target

    monkeypatch.setattr(wnd.http, "download", download)
    warehouse = FakeWarehouse()
    assert wnd.load(warehouse, tmp_path) == {"wales_new_dwellings": 92}


def test_edition_is_the_newest_published_revision(monkeypatch):
    revisions = {
        wnd.STARTS: [{"publish_at": "2026-09-24T08:30:00.000Z", "approved_at": "x"}],
        wnd.COMPLETIONS: [{"publish_at": "2026-06-25T08:30:00.000Z", "approved_at": "x"},
                          {"publish_at": "2026-12-30T08:30:00.000Z", "approved_at": None}],
    }
    monkeypatch.setattr(wnd.http, "get_json", lambda url: {"revisions": revisions[url.rsplit("/", 1)[1]]})
    assert wnd.edition() == "2026-09-24"
