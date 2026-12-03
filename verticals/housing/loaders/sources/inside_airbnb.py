"""Airbnb listings in UK cities, from Inside Airbnb.

Inside Airbnb (https://insideairbnb.com) scrapes the listings on airbnb.co.uk for selected cities about four times a
year and publishes each scrape. The "Get the data" page (`PAGE`) links the newest scrape of each city; this loader
reads that page, takes every UK city on it (London, Bristol, Greater Manchester and Edinburgh today, `REQUIRED`) and
downloads each city's summary listings file, `visualisations/listings.csv`: one row per listing on the day of the
scrape, header checked exactly (`HEADER`).

Raw columns: `city, snapshot_date, listing_id, neighbourhood, latitude, longitude, room_type, price_gbp,
minimum_nights, number_of_reviews, last_review, reviews_per_month, host_listings_count, availability_365,
number_of_reviews_ltm, licence`. One row per city and listing. `neighbourhood` is Inside Airbnb's own area (London's
boroughs, Bristol's wards, Edinburgh's neighbourhoods, Greater Manchester's wards and districts); the models place each
listing by its point instead. `price_gbp` is the nightly price on the scrape day and is blank where Airbnb showed none
(often a listing not open for booking). `host_listings_count` is how many listings the host has in that city.

Personal data is not loaded: the listing title and the host's name, id and profile id are dropped here.

Points are moved by Airbnb up to about 150 metres to hide the address, so a listing near a boundary can be placed in
the neighbouring area; council totals are sound, neighbourhood counts are approximate.

Edition: the city and scrape date of every UK city on the page, joined (`bristol=2026-09-22;...`), so a new scrape of
any city reloads them all. Only the newest scrape of each city is kept; the table is replaced in full.

Guards: the page must list every city in `REQUIRED`, the header, a listing id once per city, a known room type, numbers
that parse, points inside Great Britain, and each city at least `MINIMUM_ROWS` listings.

Licence: Creative Commons Attribution 4.0 International (CC BY 4.0), stated on the "Get the data" and "Data policies"
pages. Inside Airbnb is an independent, scraped source, not Airbnb's own data. Included at Josh's decision, 2026-12-03
(scraped source, covering four cities): https://insideairbnb.com/data-policies/. Attribution: Inside Airbnb.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sheets import write_csv
from loaders.sources import http

PAGE = "https://insideairbnb.com/get-the-data/"
LINK = re.compile(
    r"https://data\.insideairbnb\.com/united-kingdom/([a-z-]+)/([a-z-]+)/(\d{4}-\d{2}-\d{2})/visualisations/listings\.csv"
)
TABLE = "inside_airbnb_listings"
REQUIRED = {"london", "bristol", "greater-manchester", "edinburgh"}
MINIMUM_ROWS = {"london": 50_000}
DEFAULT_MINIMUM = 1_000
HEADER = [
    "id", "name", "host_id", "host_profile_id", "host_name", "neighbourhood_group", "neighbourhood", "latitude",
    "longitude", "room_type", "price", "minimum_nights", "number_of_reviews", "last_review", "reviews_per_month",
    "calculated_host_listings_count", "availability_365", "number_of_reviews_ltm", "license",
]
KEEP = {
    "id": "listing_id", "neighbourhood": "neighbourhood", "latitude": "latitude", "longitude": "longitude",
    "room_type": "room_type", "price": "price_gbp", "minimum_nights": "minimum_nights",
    "number_of_reviews": "number_of_reviews", "last_review": "last_review", "reviews_per_month": "reviews_per_month",
    "calculated_host_listings_count": "host_listings_count", "availability_365": "availability_365",
    "number_of_reviews_ltm": "number_of_reviews_ltm", "license": "licence",
}
COLUMNS = ["city", "snapshot_date", *KEEP.values()]
_TYPES = {
    "snapshot_date": "DATE", "last_review": "DATE", "latitude": "FLOAT64", "longitude": "FLOAT64",
    "price_gbp": "FLOAT64", "reviews_per_month": "FLOAT64", "minimum_nights": "INT64", "number_of_reviews": "INT64",
    "host_listings_count": "INT64", "availability_365": "INT64", "number_of_reviews_ltm": "INT64",
}
SCHEMA = [(c, _TYPES.get(c, "STRING")) for c in COLUMNS]
ROOM_TYPES = {"Entire home/apt", "Private room", "Shared room", "Hotel room"}
WHOLE = {"minimum_nights", "number_of_reviews", "host_listings_count", "availability_365", "number_of_reviews_ltm"}
DECIMAL = {"latitude", "longitude", "price_gbp", "reviews_per_month"}
# Great Britain, loosely: enough to catch a swapped or zero point
LATITUDE, LONGITUDE = (49.8, 61.0), (-8.7, 2.0)


def cities(page: str) -> dict[str, tuple[str, str]]:
    """Every UK city on the page: its slug, with its nation and newest scrape date, and the file's address."""
    found: dict[str, tuple[str, str]] = {}
    for match in LINK.finditer(page):
        _nation, city, day = match.groups()
        if city not in found or day > found[city][0]:
            found[city] = (day, match.group(0))
    missing = sorted(REQUIRED - set(found))
    if missing:
        raise ValueError(f"Inside Airbnb's page no longer lists {', '.join(missing)}")
    return found


def edition() -> str:
    return ";".join(f"{city}={day}" for city, (day, _) in sorted(cities(http.get_text(PAGE)).items()))


def parse(text: str, *, city: str, day: str, minimum: int | None = None) -> list[list[str]]:
    where = f"Inside Airbnb {city} {day}"
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    checks.check_header(next(reader, []), HEADER, where=where)
    out, seen = [], set()
    for raw in reader:
        if not raw:
            continue
        if len(raw) != len(HEADER):
            raise ValueError(f"{where} line {reader.line_num}: {len(raw)} cells, the header has {len(HEADER)}")
        row = dict(zip(HEADER, raw))
        listing = row["id"].strip()
        if not listing.isdigit():
            raise ValueError(f"{where} line {reader.line_num}: listing id {listing!r} is not a number")
        if listing in seen:
            raise ValueError(f"{where}: listing {listing} twice")
        seen.add(listing)
        place = f"{where} listing {listing}"
        if row["room_type"] not in ROOM_TYPES:
            raise ValueError(f"{place}: unknown room type {row['room_type']!r}")
        values = {KEEP[k]: row[k].strip() for k in KEEP}
        values["price_gbp"] = values["price_gbp"].replace("$", "").replace("£", "").replace(",", "")
        for column in WHOLE:
            if values[column] and not values[column].isdigit():
                raise ValueError(f"{place}: {column} {values[column]!r} is not a whole number")
        for column in DECIMAL:
            values[column] = checks.number(values[column], where=f"{place}: {column}")
        lat, lon = float(values["latitude"] or 0), float(values["longitude"] or 0)
        if not (LATITUDE[0] <= lat <= LATITUDE[1] and LONGITUDE[0] <= lon <= LONGITUDE[1]):
            raise ValueError(f"{place}: point {lat}, {lon} is not in Great Britain")
        if values["last_review"] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", values["last_review"]):
            raise ValueError(f"{place}: last_review {values['last_review']!r} is not a date")
        out.append([city, day, *values.values()])
    floor = minimum if minimum is not None else MINIMUM_ROWS.get(city, DEFAULT_MINIMUM)
    if len(out) < floor:
        raise ValueError(f"{where}: only {len(out)} listings, expected at least {floor}; the file looks truncated")
    return out


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows = []
    for city, (day, url) in sorted(cities(http.get_text(PAGE)).items()):
        file = http.download(url, workdir / f"inside_airbnb_{city}.csv", headers=http.BROWSER_HEADERS)
        rows += parse(file.read_text(encoding="utf-8"), city=city, day=day)
    target = write_csv([COLUMNS, *rows], workdir / f"{TABLE}.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
