import json

import pytest

from loaders.sources import ofgem_retail as ofgem


def _page(charts: dict[str, str], heading: str = "Retail highlights October 2026") -> str:
    buttons = "".join(
        "<button data-js-chart-modal-button data-js-chart-modal-data='"
        + json.dumps({"id": "1", "name": title, "chart": chart_id}).replace('"', "&quot;") + "'>x</button>"
        for title, chart_id in charts.items())
    return f"<html><h2>{heading}</h2>{buttons}</html>"


def _all_charts() -> dict[str, str]:
    return {f"{start} (GB) ": f"id_{key}" for key, start in ofgem.CHARTS.items()}


def test_find_charts_matches_titles_and_reads_the_highlights_month():
    found, highlights = ofgem.find_charts(_page(_all_charts()))
    assert highlights == "October 2026"
    assert found["gas_market_share"] == ("id_gas_market_share", "Gas supply market shares by company: Domestic (GB)")
    assert set(found) == set(ofgem.CHARTS)


def test_find_charts_raises_when_a_chart_is_missing():
    charts = _all_charts()
    del charts["Average switching time for domestic customers (GB) "]
    with pytest.raises(ValueError, match="switching_time"):
        ofgem.find_charts(_page(charts))


def test_chart_csv_unescapes_the_script():
    script = 'x({"data":{"csv":"\\"Period\\",\\"British Gas\\"\\n\\"2004 Q1\\",24"}})'
    assert ofgem.chart_csv(script, key="k") == '"Period","British Gas"\n"2004 Q1",24'


def test_read_chart_makes_long_rows_and_skips_empty_cells():
    rows = ofgem.read_chart('"Period","British Gas","Fuse Energy"\n"2004 Q1",24,\n"2026 Q2",20.5,1.1\n', key="k", title="T")
    assert rows == [["k", "T", 1, "2004 Q1", 1, "British Gas", "24"],
                    ["k", "T", 2, "2026 Q2", 1, "British Gas", "20.5"],
                    ["k", "T", 2, "2026 Q2", 2, "Fuse Energy", "1.1"]]


def test_read_chart_reads_semicolon_files():
    rows = ofgem.read_chart('null;"Wholesale costs";"Bill"\n2009;621;1095\n', key="k", title="T")
    assert [r[3:] for r in rows] == [["2009", 1, "Wholesale costs", "621"], ["2009", 2, "Bill", "1095"]]


def test_read_chart_refuses_text_in_a_number_cell():
    with pytest.raises(ValueError, match="not a plain number"):
        ofgem.read_chart('"Period","British Gas"\n"2004 Q1",n/a\n', key="k", title="T")


def test_read_chart_refuses_a_short_row():
    with pytest.raises(ValueError, match="cells"):
        ofgem.read_chart('"Period","A","B"\n"2004 Q1",1\n', key="k", title="T")
