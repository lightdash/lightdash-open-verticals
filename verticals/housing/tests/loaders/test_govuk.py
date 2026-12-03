import json
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import govuk

FIXTURES = Path(__file__).parent.parent / "fixtures" / "govuk"
COLLECTION = "government/collections/mortgage-and-landlord-possession-statistics"
PAGE = "government/statistics/mortgage-and-landlord-possession-statistics-july-to-september-2026"


@pytest.fixture
def api(monkeypatch):
    """Serve the saved gov.uk content API responses and record the URLs asked for."""
    asked = []
    served = {COLLECTION: "collection.json", PAGE: "page.json"}

    def fake(url, **kwargs):
        asked.append(url)
        path = url.removeprefix("https://www.gov.uk/api/content/")
        return json.loads((FIXTURES / served[path]).read_text())

    monkeypatch.setattr(govuk.http, "get_json", fake)
    return asked


def test_latest_release_is_the_newest_document_in_the_collection(api):
    assert govuk.latest_release(COLLECTION) == PAGE
    assert api == [f"https://www.gov.uk/api/content/{COLLECTION}"]


def test_latest_release_ignores_withdrawn_documents(monkeypatch):
    docs = [
        {"base_path": "/a", "public_updated_at": "2026-02-01T00:00:00Z", "withdrawn": False},
        {"base_path": "/b", "public_updated_at": "2026-03-01T00:00:00Z", "withdrawn": True},
    ]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"links": {"documents": docs}})
    assert govuk.latest_release("c") == "a"


def test_latest_release_follows_list_order_not_update_time(monkeypatch):
    docs = [
        {"base_path": "/new", "public_updated_at": "2026-11-12T14:11:31Z"},
        {"base_path": "/old-but-corrected", "public_updated_at": "2026-12-01T09:00:00Z"},
    ]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"links": {"documents": docs}})
    assert govuk.latest_release("c") == "new"


def test_latest_release_can_be_narrowed_by_title(monkeypatch):
    docs = [
        {"base_path": "/guidance", "title": "Guidance: how to read these", "public_updated_at": "2026-11-12T00:00:00Z"},
        {"base_path": "/stats", "title": "Possession statistics: July 2026", "public_updated_at": "2026-11-01T00:00:00Z"},
    ]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"links": {"documents": docs}})
    assert govuk.latest_release("c", title_startswith="Possession") == "stats"
    with pytest.raises(LookupError, match="Nope"):
        govuk.latest_release("c", title_startswith="Nope")


def test_latest_release_raises_on_an_empty_collection(monkeypatch):
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"links": {}})
    with pytest.raises(LookupError, match="c"):
        govuk.latest_release("c")


def test_attachments_lists_files_and_skips_html_pages(api):
    found = govuk.attachments(PAGE)
    assert [a.filename for a in found] == [
        "Mortgage_and_Landlord_Possession_Tables_Q3_July_to_September_2026.ods",
        "Mortgage_and_Landlord_Possession_Accessible_Tables_Q3_Jul_to_Sep_2026.ods",
        "Main_CSVs.zip",
    ]
    first = found[0]
    assert first.title == "Mortgage and landlord possession statistical tables: July to September 2026"
    assert first.url.startswith("https://assets.publishing.service.gov.uk/media/")
    assert all(a.filename for a in found)


def test_attachments_tolerates_a_page_without_any(monkeypatch):
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"details": {}})
    assert govuk.attachments("p") == []


def test_updated_at_is_an_iso_date(api):
    assert govuk.updated_at(PAGE) == "2026-11-12"


def _items():
    return [
        govuk.Attachment("Tables: 2026", "u1", "tables.ods"),
        govuk.Attachment("Accessible tables: 2026", "u2", "accessible.ods"),
        govuk.Attachment("Tables: 2025", "u3", "tables_old.ods"),
    ]


def test_find_attachment_by_title_prefix_and_by_filename():
    items = _items()
    assert govuk.find_attachment(items, title_startswith="Accessible").url == "u2"
    assert govuk.find_attachment(items, filename="tables_old.ods").url == "u3"
    assert govuk.find_attachment(items, title_startswith="Tables", filename="tables.ods").url == "u1"


def test_find_attachment_raises_when_none_match():
    with pytest.raises(LookupError, match="no attachment"):
        govuk.find_attachment(_items(), title_startswith="Nope")


def test_find_attachment_raises_when_two_match():
    with pytest.raises(LookupError, match="2 attachments"):
        govuk.find_attachment(_items(), title_startswith="Tables")


def test_find_attachment_with_no_condition_raises():
    with pytest.raises(ValueError, match="condition"):
        govuk.find_attachment(_items())


def test_updated_at_raises_clearly_when_the_timestamp_is_missing(monkeypatch):
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {})
    with pytest.raises(LookupError, match="p.*public_updated_at"):
        govuk.updated_at("p")


def test_updated_at_converts_to_the_uk_day(monkeypatch):
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"public_updated_at": "2026-07-14T23:30:00Z"})
    assert govuk.updated_at("p") == "2026-07-15"


def test_title_match_ignores_capitals_and_repeated_spaces(monkeypatch):
    docs = [
        {"title": "Methodology", "base_path": "/m"},
        {"title": "Mortgage and landlord possession statistics:  April to June 2025", "base_path": "/older"},
        {"title": "MORTGAGE  AND LANDLORD possession statistics: January to March 2025", "base_path": "/oldest"},
    ]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"links": {"documents": docs}})
    assert govuk.latest_release("c", title_startswith="Mortgage and landlord  Possession statistics") == "older"


def _ofsted(monkeypatch, name="ofsted_attachments.json"):
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: json.loads((FIXTURES / name).read_text()))
    return govuk.attachments("any")


LATEST = "Management information - state-funded schools - latest inspections as at "


def test_newest_dated_attachment_picks_the_newest_across_every_date_spelling(monkeypatch):
    items = _ofsted(monkeypatch)
    found, day = govuk.newest_dated_attachment(items, title_startswith=LATEST)
    assert found.title.endswith("31 October 2026")
    assert day == date(2026, 10, 31)


def test_newest_dated_attachment_ignores_other_titles(monkeypatch):
    items = _ofsted(monkeypatch)
    _, day = govuk.newest_dated_attachment(items, title_startswith=LATEST)
    assert day.year == 2026  # the 2015 and 2019 titles never win


@pytest.mark.parametrize(
    "text, expected",
    [("31 Jan 2026", date(2026, 1, 31)), ("30 Sep 2026", date(2026, 9, 30)), ("30 Sept 2026", date(2026, 9, 30)),
     ("31 October 2026", date(2026, 10, 31)), ("30 June 2024", date(2024, 6, 30))],
)
def test_newest_dated_attachment_parses_each_spelling(text, expected):
    item = govuk.Attachment(f"{LATEST}{text}", "u", "f")
    assert govuk.newest_dated_attachment([item], title_startswith=LATEST)[1] == expected


def test_newest_dated_attachment_raises_when_no_title_parses():
    items = [govuk.Attachment(f"{LATEST}sometime soon", "u", "f"), govuk.Attachment("Other", "u", "g")]
    with pytest.raises(LookupError):
        govuk.newest_dated_attachment(items, title_startswith=LATEST)
