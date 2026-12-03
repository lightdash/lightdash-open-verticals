import json

import pytest

from loaders.sources import ofgem_wholesale as wholesale


def _page(titles: list[str]) -> str:
    return "".join(
        "<button data-js-chart-modal-data='" + json.dumps({"id": "1", "name": t, "chart": f"id{i}"}).replace('"', "&quot;") + "'>x</button>"
        for i, t in enumerate(titles))


def test_find_charts_matches_each_title_once():
    titles = [start + " (Great Britain)" for start in wholesale.CHARTS.values()] + ["Gas bid-offer spreads by contract type"]
    found = wholesale.find_charts(_page(titles))
    assert set(found) == set(wholesale.CHARTS)
    assert found["spark_dark_spreads"][1] == "Spark and dark spreads (Great Britain)"


def test_find_charts_raises_when_a_chart_is_missing():
    titles = [start for key, start in wholesale.CHARTS.items() if key != "gas_day_ahead_monthly"]
    with pytest.raises(ValueError, match="gas_day_ahead_monthly"):
        wholesale.find_charts(_page(titles))
