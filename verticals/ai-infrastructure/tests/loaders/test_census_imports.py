import pytest

from loaders.sources.census_imports import check_months, is_country, parse

HEADER = ["CTY_CODE", "CTY_NAME", "I_COMMODITY", "I_COMMODITY_LDESC", "GEN_VAL_MO", "CON_VAL_MO", "CAL_DUT_MO",
          "GEN_QY1_MO", "UNIT_QY1", "time", "COMM_LVL", "I_COMMODITY"]
GPUS = "PROCESSORS (INCLUDING MICROPROCESSORS): GRAPHICS PROCESSING UNITS (GPUS)"


def row(code, name, *numbers, unit="NO", month="2025-06"):
    return [code, name, "8542310040", GPUS, *numbers, unit, month, "HS10", "8542310040"]


PAYLOAD = [
    HEADER,
    row("5830", "TAIWAN", "64835528", "61804309", "0", "828625"),
    row("5700", "CHINA", "6260", "16636", "24615", "190"),
    row("5880", "JAPAN", "0", "0", "0", "0"),
    row("-", "TOTAL FOR ALL COUNTRIES", "87853372", "85047187", "25216", "850320"),
    row("0003", "EUROPEAN UNION", "3779226", "3779226", "0", "16485"),
    row("5XXX", "ASIA", "84000000", "81000000", "25216", "833000"),
]


def test_countries_are_kept_with_every_measure():
    assert ["2025-06-01", "5830", "TAIWAN", "8542310040", GPUS, "64835528", "61804309", "0", "828625", "NO"] in parse(PAYLOAD)


def test_groups_of_countries_and_empty_rows_are_dropped():
    assert {r[1] for r in parse(PAYLOAD)} == {"5830", "5700"}


def test_a_row_with_duty_but_no_general_value_is_kept():
    payload = [HEADER, row("5700", "CHINA", "0", "16636", "24615", "0")]
    assert len(parse(payload)) == 1


def test_a_missing_unit_loads_blank():
    payload = [HEADER, row("5830", "TAIWAN", "100", "100", "0", "0", unit="-")]
    assert parse(payload)[0][-1] == ""


def test_a_value_that_is_not_a_whole_number_stops_the_load():
    payload = [HEADER, row("5830", "TAIWAN", "1.5e7", "100", "0", "0")]
    with pytest.raises(ValueError, match="GEN_VAL_MO"):
        parse(payload)


@pytest.mark.parametrize("code,expected", [("5830", True), ("1220", True), ("-", False), ("0003", False),
                                           ("5XXX", False), ("", False)])
def test_is_country(code, expected):
    assert is_country(code) is expected


def _rows(months, per_month=1000):
    return [[f"{m}-01"] for m in months for _ in range(per_month)]


def test_whole_months_pass():
    check_months(_rows(["2013-01", "2013-02"]), "2013-02")


def test_a_missing_month_stops_the_load():
    with pytest.raises(ValueError, match="gap"):
        check_months(_rows(["2013-01", "2013-03"]), "2013-03")


def test_a_thin_month_stops_the_load():
    with pytest.raises(ValueError, match="truncated"):
        check_months(_rows(["2013-01"]) + _rows(["2013-02"], per_month=10), "2013-02")


def test_a_late_start_stops_the_load():
    with pytest.raises(ValueError, match="should start"):
        check_months(_rows(["2013-02"]), "2013-02")


def test_stopping_short_of_the_newest_month_stops_the_load():
    with pytest.raises(ValueError, match="newest"):
        check_months(_rows(["2013-01"]), "2013-02")
