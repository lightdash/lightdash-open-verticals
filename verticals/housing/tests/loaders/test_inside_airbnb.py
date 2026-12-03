"""Inside Airbnb listings for UK cities."""

import csv
import io

import pytest

from loaders.sources import inside_airbnb as ia
from tests.loaders.fakes import FakeWarehouse

PAGE = "".join(
    f'<a href="https://data.insideairbnb.com/united-kingdom/{nation}/{city}/{day}/visualisations/listings.csv">x</a>'
    for nation, city, day in [
        ("england", "london", "2026-06-10"), ("england", "london", "2026-09-17"), ("england", "bristol", "2026-09-22"),
        ("england", "greater-manchester", "2026-09-22"), ("scotland", "edinburgh", "2026-09-19"),
    ]
)


def _row(listing="1", room="Entire home/apt", price="120", lat="51.5", lon="-0.1", **over):
    row = {
        "id": listing, "name": "Lovely flat", "host_id": "9", "host_profile_id": "99", "host_name": "Sam",
        "neighbourhood_group": "", "neighbourhood": "Camden", "latitude": lat, "longitude": lon, "room_type": room,
        "price": price, "minimum_nights": "2", "number_of_reviews": "10", "last_review": "2026-08-01",
        "reviews_per_month": "0.5", "calculated_host_listings_count": "1", "availability_365": "200",
        "number_of_reviews_ltm": "3", "license": "",
    }
    row.update(over)
    return [row[h] for h in ia.HEADER]


def _text(*rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(ia.HEADER)
    writer.writerows(rows or [_row()])
    return out.getvalue()


def test_takes_the_newest_scrape_of_every_uk_city():
    found = ia.cities(PAGE)
    assert set(found) == {"london", "bristol", "greater-manchester", "edinburgh"}
    assert found["london"][0] == "2026-09-17"


def test_edition_names_every_city_and_date(monkeypatch):
    monkeypatch.setattr(ia.http, "get_text", lambda url: PAGE)
    assert ia.edition() == "bristol=2026-09-22;edinburgh=2026-09-19;greater-manchester=2026-09-22;london=2026-09-17"


def test_a_city_missing_from_the_page_raises():
    with pytest.raises(ValueError, match="no longer lists edinburgh"):
        ia.cities(PAGE.replace("edinburgh", "glasgow"))


def test_personal_data_is_dropped_and_columns_are_named():
    (row,) = ia.parse(_text(), city="london", day="2026-09-17", minimum=1)
    record = dict(zip(ia.COLUMNS, row))
    assert record["listing_id"] == "1" and record["price_gbp"] == "120"
    assert "Sam" not in row and "Lovely flat" not in row and "9" not in (record["listing_id"],)
    assert ia.COLUMNS[:3] == ["city", "snapshot_date", "listing_id"]


def test_a_price_with_a_currency_sign_is_plain():
    (row,) = ia.parse(_text(_row(price="£1,250.00")), city="london", day="2026-09-17", minimum=1)
    assert dict(zip(ia.COLUMNS, row))["price_gbp"] == "1250.00"


@pytest.mark.parametrize(
    "row, message",
    [
        (_row(room="Castle"), "unknown room type"),
        (_row(lat="0", lon="0"), "not in Great Britain"),
        (_row(minimum_nights="two"), "not a whole number"),
        (_row(listing="abc"), "not a number"),
    ],
)
def test_bad_rows_raise(row, message):
    with pytest.raises(ValueError, match=message):
        ia.parse(_text(row), city="london", day="2026-09-17", minimum=1)


def test_a_repeated_listing_raises():
    with pytest.raises(ValueError, match="listing 1 twice"):
        ia.parse(_text(_row(), _row()), city="london", day="2026-09-17", minimum=1)


def test_a_short_file_raises():
    with pytest.raises(ValueError, match="only 1 listings, expected at least 50000"):
        ia.parse(_text(), city="london", day="2026-09-17")


def test_load_reads_every_city(monkeypatch, tmp_path):
    monkeypatch.setattr(ia.http, "get_text", lambda url: PAGE)
    monkeypatch.setattr(ia, "MINIMUM_ROWS", {})
    monkeypatch.setattr(ia, "DEFAULT_MINIMUM", 1)

    def download(url, target, **kwargs):
        target.write_text(_text(), encoding="utf-8")
        return target

    monkeypatch.setattr(ia.http, "download", download)
    warehouse = FakeWarehouse()
    assert ia.load(warehouse, tmp_path) == {"inside_airbnb_listings": 4}
    assert {r[0] for r in warehouse.tables["inside_airbnb_listings"]} == ia.REQUIRED
