import json
from pathlib import Path

import pytest

from loaders.sources import hn_launches
from loaders.sources.hn_launches import fetch, parse

FIXTURE = json.loads((Path(__file__).parent.parent / "fixtures" / "hn_launches.json").read_text())


def test_only_titles_starting_with_launch_hn_are_kept():
    # The real search results include posts that only mention Launch HN, like the fourth one in the fixture.
    rows = parse(FIXTURE)
    assert [r[1].split(":")[0] for r in rows] == ["Launch HN"] * 3


def test_fetch_walks_back_until_a_short_page(monkeypatch):
    monkeypatch.setattr(hn_launches, "PAGE_SIZE", 2)
    pages = [FIXTURE[:2], FIXTURE[2:3]]
    asked = []

    def page(before):
        asked.append(before)
        return pages[len(asked) - 1]

    assert len(fetch(page)) == 3
    assert asked == [None, min(h["created_at_i"] for h in FIXTURE[:2])]


def test_fetch_stops_if_the_search_does_not_move_back(monkeypatch):
    monkeypatch.setattr(hn_launches, "PAGE_SIZE", 2)
    with pytest.raises(ValueError, match="did not move back"):
        fetch(lambda before: FIXTURE[:2])
