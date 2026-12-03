import json
from pathlib import Path

import pytest

from loaders.sources import ons

FIXTURES = Path(__file__).parent.parent / "fixtures" / "ons"
DATASET = "/economy/inflationandpriceindices/datasets/priceindexofprivaterentsukmonthlypricestatistics"
BASE = "https://www.ons.gov.uk"


@pytest.fixture
def api(monkeypatch):
    """Serve the saved ONS /data responses; record each call and its pause."""
    calls = []
    monkeypatch.setattr(ons.time, "sleep", lambda seconds: calls.append(("sleep", seconds)))
    served = {f"{BASE}{DATASET}/data": "landing.json", f"{BASE}{DATASET}/18november2026/data": "edition.json"}

    def fake(url, *, pause=0.0):
        calls.append((url, pause))
        return json.loads((FIXTURES / served[url]).read_text())

    monkeypatch.setattr(ons.http, "get_json", fake)
    return calls


def test_release_date_is_the_landing_release_date(api):
    assert ons.release_date(DATASET) == "2026-11-18"


def test_release_date_uses_the_uk_calendar_day(monkeypatch):
    landing = {"description": {"releaseDate": "2026-07-14T23:00:00.000Z"}}
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: landing)
    assert ons.release_date(DATASET) == "2026-07-15"


def test_current_file_url_walks_landing_then_edition(api):
    assert ons.current_file_url(DATASET) == (
        f"{BASE}/file?uri={DATASET}/18november2026/priceindexofprivaterentsukmonthlypricestatistics10.xlsx"
    )
    assert [c[0] for c in api if c[0] != "sleep"] == [f"{BASE}{DATASET}/data", f"{BASE}{DATASET}/18november2026/data"]


def test_every_ons_call_pauses_three_seconds(api):
    ons.current_file_url(DATASET)
    assert all(c[1] == 3 for c in api if c[0] != "sleep")


def test_current_file_url_raises_when_no_file_has_the_suffix(api):
    with pytest.raises(LookupError, match=r"\.zip"):
        ons.current_file_url(DATASET, suffix=".zip")


def test_current_file_url_raises_when_the_landing_lists_no_editions(monkeypatch):
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: {"datasets": []})
    with pytest.raises(LookupError, match="editions"):
        ons.current_file_url(DATASET)


def test_a_pause_follows_the_last_json_call_so_the_download_cannot_forget_it(api):
    ons.current_file_url(DATASET)
    assert api[-1] == ("sleep", 3.0)


def test_current_file_url_raises_when_the_edition_date_disagrees_with_the_release_date(monkeypatch):
    monkeypatch.setattr(ons.time, "sleep", lambda s: None)
    landing = {"description": {"releaseDate": "2026-11-18T00:00:00.000Z"}, "datasets": [{"uri": f"{DATASET}/21october2026"}]}
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: landing if url.endswith(f"{DATASET}/data") else {"downloads": [{"file": "a.xlsx"}]})
    with pytest.raises(LookupError, match="21october2026.*2026-11-18"):
        ons.current_file_url(DATASET)


def test_current_file_url_accepts_an_edition_without_a_date(monkeypatch):
    monkeypatch.setattr(ons.time, "sleep", lambda s: None)
    landing = {"description": {"releaseDate": "2026-03-26T00:00:00.000Z"}, "datasets": [{"uri": f"{DATASET}/current"}]}
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: landing if url.endswith(f"{DATASET}/data") else {"downloads": [{"file": "a.xlsx"}]})
    assert ons.current_file_url(DATASET).endswith("/current/a.xlsx")


def test_release_date_raises_clearly_when_the_landing_has_none(monkeypatch):
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: {"description": {}})
    with pytest.raises(LookupError, match="releaseDate"):
        ons.release_date(DATASET)


def test_edition_uris_lists_every_edition_newest_first(api):
    assert ons.edition_uris(DATASET) == [f"{DATASET}/18november2026", f"{DATASET}/21october2026"]


def test_edition_uris_raises_when_there_are_none(monkeypatch):
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: {"datasets": []})
    with pytest.raises(LookupError, match="no editions"):
        ons.edition_uris(DATASET)


def test_edition_file_url_pauses_before_and_after_its_one_json_call(api):
    url = ons.edition_file_url(f"{DATASET}/18november2026")
    assert url == f"{BASE}/file?uri={DATASET}/18november2026/priceindexofprivaterentsukmonthlypricestatistics10.xlsx"
    assert api == [(f"{BASE}{DATASET}/18november2026/data", 3.0), ("sleep", 3.0)]


POP = "/peoplepopulationandcommunity/populationandmigration/populationestimates/datasets/populationestimatesforukenglandandwalesscotlandandnorthernireland"
LSOA = "/peoplepopulationandcommunity/populationandmigration/populationestimates/datasets/lowersuperoutputareamidyearpopulationestimates"


@pytest.fixture
def lsoa_api(monkeypatch):
    editions = json.loads((FIXTURES / "lsoa_editions.json").read_text())
    landing = json.loads((FIXTURES / "lsoa_landing.json").read_text())

    def fake(url, *, pause=0.0):
        path = url.removeprefix(BASE).removesuffix("/data")
        return landing if path == LSOA else editions[path]

    monkeypatch.setattr(ons.http, "get_json", fake)


def test_newest_edition_takes_the_highest_matching_year_wherever_it_sits(monkeypatch):
    landing = json.loads((FIXTURES / "population_landing.json").read_text())
    assert not landing["datasets"][0]["uri"].endswith("/mid2025")
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: landing)
    assert ons.newest_edition(POP, slug=r"mid(\d{4})") == f"{POP}/mid2025"


def test_newest_edition_raises_when_no_slug_matches(monkeypatch):
    landing = json.loads((FIXTURES / "population_landing.json").read_text())
    monkeypatch.setattr(ons.http, "get_json", lambda url, *, pause=0.0: landing)
    with pytest.raises(LookupError):
        ons.newest_edition(POP, slug=r"nothing(\d{4})")


def test_editions_with_file_returns_the_four_workbooks_and_skips_the_rest(lsoa_api):
    found = ons.editions_with_file(LSOA, file=r"sapelsoasyoa\d{8}\.xlsx")
    assert found == [
        (f"{LSOA}/mid2022revisednov2025tomid2024", "sapelsoasyoa20222024.xlsx", "2025-11-07"),
        (f"{LSOA}/mid2019tomid2022", "sapelsoasyoa20192022.xlsx", "2024-11-25"),
        (f"{LSOA}/mid2015tomid2018", "sapelsoasyoa20152018.xlsx", "2024-11-25"),
        (f"{LSOA}/mid2011tomid2014", "sapelsoasyoa20112014.xlsx", "2024-11-25"),
    ]
