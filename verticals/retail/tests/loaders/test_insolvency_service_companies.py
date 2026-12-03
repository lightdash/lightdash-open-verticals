import pytest

from loaders.sources.insolvency_service_companies import check_licence, check_months, count, latest_release, records_link

HEADER = "company_number,company_name,register_location,case_type,month_registered,sic07_1_digit,sic07_2_digit,sic07_3_digit,sic07_4_digit,sic07_5_digit,is_bulk\n"


def test_newest_release_is_picked_from_the_collection():
    html = ('<a href="/government/statistics/company-insolvencies-september-2026">x</a>'
            '<a href="/government/statistics/company-insolvencies-october-2026">x</a>'
            '<a href="/government/statistics/company-insolvencies-december-2025">x</a>')
    assert latest_release(html) == ("https://www.gov.uk/government/statistics/company-insolvencies-october-2026", "2026-10")


def test_collection_without_releases_fails():
    with pytest.raises(ValueError, match="no monthly release"):
        latest_release("<p>nothing</p>")


def test_record_level_zip_is_found():
    html = '<a href="https://assets.publishing.service.gov.uk/media/abc/Record-level_data_for_England.zip">zip</a>'
    assert records_link(html).endswith("Record-level_data_for_England.zip")


def test_records_are_counted_without_names():
    text = HEADER + ("1,SHOP ONE LTD,England/Wales,Compulsory Liquidation,2026-10,G,47,477,4771,47710,\n"
                     "2,SHOP TWO LTD,England/Wales,Compulsory Liquidation,2026-10,G,47,477,4771,47710,\n"
                     "3,LE RÊVE LTD,Scotland,In Administration,2026-09,G,47,479,4791,47910,Y\n")
    rows, records = count(text)
    assert records == 3
    assert ["2026-10-01", "England/Wales", "Compulsory Liquidation", "G", "47", "4771", "47710", "false", 2] in rows
    assert ["2026-09-01", "Scotland", "In Administration", "G", "47", "4791", "47910", "true", 1] in rows
    assert not any("SHOP" in str(cell) for row in rows for cell in row)


def test_blank_industry_codes_become_na():
    rows, _ = count(HEADER + "1,X,England/Wales,Creditors Voluntary Liquidation,2026-10,,,,,,\n")
    assert rows[0][3:7] == ["NA", "NA", "NA", "NA"]


def test_missing_column_fails():
    with pytest.raises(ValueError, match="missing columns"):
        count("company_number,month_registered\n1,2026-10\n")


def test_bad_month_fails():
    with pytest.raises(ValueError, match="not a month"):
        count(HEADER + "1,X,England/Wales,Compulsory Liquidation,Oct 2026,G,47,477,4771,47710,\n")


def test_licence_must_be_named():
    check_licence("Licence,Open Government Licence 3.0")
    with pytest.raises(ValueError, match="Open Government Licence"):
        check_licence("Licence,All rights reserved")


def months(first, last):
    out, (y, m) = [], first
    while (y, m) <= last:
        out.append([f"{y}-{m:02d}-01"])
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def test_months_must_run_from_january_2016_to_the_release():
    check_months(months((2016, 1), (2026, 10)), "2026-10")
    with pytest.raises(ValueError, match="should start"):
        check_months(months((2017, 1), (2026, 10)), "2026-10")
    with pytest.raises(ValueError, match="newest month"):
        check_months(months((2016, 1), (2026, 9)), "2026-10")
    with pytest.raises(ValueError, match="gap"):
        check_months(months((2016, 1), (2020, 1)) + months((2020, 3), (2026, 10)), "2026-10")
