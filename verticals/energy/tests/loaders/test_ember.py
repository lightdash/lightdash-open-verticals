from datetime import date

import pytest

from loaders.sources import ember_generation as gen
from loaders.sources import ember_wholesale_prices as prices

GEN_HEADER = ("Area,ISO 3 code,Date,Area type,Electricity source,Is aggregated source,Generation (TWh),"
              "Generation YoY change (TWh),Generation YoY change (%),Share of generation (%),"
              "Share of generation YoY change (% points),Emissions (MtCO2e),Emissions YoY change (MtCO2e),"
              "Emissions YoY change (%),Share of emissions (%),Emissions intensity (gCO2e/kWh),Continent,Ember region,"
              "EU member,OECD member,G20 member,G7 member,ASEAN member")


def _gen_line(area="United Kingdom", iso="GBR", month="2026-10-01", source="Total generation", aggregate="True",
              twh="24.641", emissions="4.672", intensity="189.603"):
    return (f"{area},{iso},{month},Country or economy,{source},{aggregate},{twh},,,100.0,,{emissions},,,100.0,{intensity},"
            "Europe,Europe,False,True,True,True,False")


def test_generation_parse_keeps_the_columns_it_needs():
    rows = gen.parse("\n".join([GEN_HEADER, _gen_line(), _gen_line(source="Demand", twh="25.896", emissions="", intensity="")]))
    assert rows[0] == ["United Kingdom", "GBR", "2026-10-01", "Country or economy", "Total generation", "true", "24.641",
                       "100.0", "4.672", "189.603", "Europe", "Europe", "false", "true"]
    assert rows[1][8:10] == ["", ""]


def test_generation_parse_refuses_a_missing_column():
    with pytest.raises(ValueError, match="missing columns"):
        gen.parse(GEN_HEADER.replace("Electricity source", "Fuel") + "\n" + _gen_line())


def test_generation_parse_refuses_a_bad_flag():
    with pytest.raises(ValueError, match="True or False"):
        gen.parse(GEN_HEADER + "\n" + _gen_line(aggregate="1"))


def test_generation_check_needs_the_uk_and_france(monkeypatch):
    monkeypatch.setattr(gen, "MINIMUM_ROWS", 1)
    rows = gen.parse(GEN_HEADER + "\n" + _gen_line())
    with pytest.raises(ValueError, match="FRA"):
        gen.check(rows, today=date(2026, 12, 3))


def test_generation_check_refuses_a_stale_file(monkeypatch):
    monkeypatch.setattr(gen, "MINIMUM_ROWS", 1)
    rows = gen.parse("\n".join([GEN_HEADER, _gen_line(month="2025-01-01"), _gen_line("France", "FRA", "2025-01-01")]))
    with pytest.raises(ValueError, match="months old"):
        gen.check(rows, today=date(2026, 12, 3))


def test_generation_check_refuses_a_repeat(monkeypatch):
    monkeypatch.setattr(gen, "MINIMUM_ROWS", 1)
    rows = gen.parse("\n".join([GEN_HEADER, _gen_line(), _gen_line()]))
    with pytest.raises(ValueError, match="repeated"):
        gen.check(rows, today=date(2026, 12, 3))


PRICE_HEADER = "Country,ISO3 Code,Date,Price (EUR/MWhe)"


def test_prices_parse_reads_rows():
    assert prices.parse(PRICE_HEADER + "\nAustria,AUT,2015-01-01,29.94\n") == [["Austria", "AUT", "2015-01-01", "29.94"]]


def test_prices_parse_refuses_new_headings():
    with pytest.raises(ValueError, match="headings"):
        prices.parse("Country,ISO3,Date,Price\nAustria,AUT,2015-01-01,29.94")


def test_prices_parse_refuses_a_month_before_2015():
    with pytest.raises(ValueError, match="earlier"):
        prices.parse(PRICE_HEADER + "\nAustria,AUT,2014-12-01,29.94")


def test_prices_check_needs_the_big_three(monkeypatch):
    monkeypatch.setattr(prices, "MINIMUM_ROWS", 1)
    with pytest.raises(ValueError, match="DEU"):
        prices.check(prices.parse(PRICE_HEADER + "\nUnited Kingdom,GBR,2016-06-01,50\nFrance,FRA,2015-01-01,40"))
