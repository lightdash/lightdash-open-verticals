"""Department for Transport NaPTAN (National Public Transport Access Nodes): every stop point in Great Britain.

The national file is one CSV at a fixed address on the NaPTAN API (`URL`), the same bytes as the download on
beta-naptan.dft.gov.uk; the API host is used because the site host is labelled beta. It is the live dataset, updated
through the day as local authorities upload their areas, with no editions and no `Last-Modified` header, so the
edition label is today's UK date and a weekly run reloads it every time. Northern Ireland is not covered.

The file is UTF-8 without a byte order mark, LF line ends, the header on row 1 (43 columns, checked exactly), one
row per stop point, about 435,000 rows (435,841 on 28 November 2026). Missing values are empty. Twelve of the 43
published columns are kept, under raw names (`COLUMNS`); the rest (alternative names, street, indicator, bearing,
the gazetteer locality code, creation time and revision fields) are dropped here. Every row is loaded, whatever its
`Status` (active, inactive or pending); the filter to active stops is in staging.

Values are as published, with two exceptions for the grid reference: a space before an easting or northing (two rows
in Scotland) is dropped, and a reference with an easting or northing of 0 is not a location, so both are emptied
(the rows at the grid's origin, easting 0 or 7 and northing 0, all inactive). Longitude and latitude are blank on
about 34,000 rows that do have an easting and northing; those rows are kept, and stops are placed by easting and
northing. `ModificationDateTime` is kept as text (mixed precision, a 1969 placeholder, some blanks); staging parses
it. `ATCOCode` must be unique and the file must hold at least `MINIMUM_ROWS` rows, so a truncated download fails.

A stop point is an access point, not a service: a stop served once a week counts the same as one served every five
minutes, and NaPTAN holds no frequency data. A station appears as several rows (entrances, an interchange area and
platforms), so counts per mode should take one stop type.

`StopType` codes, from Table 6-1 of the NaPTAN schema guide (NaPTANSchemaGuide-2.5-v0.67, linked from
https://www.gov.uk/government/publications/national-public-transport-access-node-schema):

  BCT  on-street bus, coach or trolley stop
  BCS  bus or coach bay, stand or stance within a bus or coach station
  BCQ  bus or coach station variable bay
  BCE  bus or coach station entrance
  BST  bus or coach station access area
  RSE  rail station entrance
  RLY  railway interchange area (the station itself)
  RPL  railway platform
  TMU  tram, metro or underground entrance
  MET  underground or metro interchange area (the station itself)
  PLT  underground or metro platform
  FTD  ferry terminal or dock entrance
  FER  ferry or port interchange area
  FBT  ferry or port berth
  AIR  airport entrance
  GAT  airport interchange area
  TXR  taxi rank (head of)
  STR  shared taxi rank (head of)

The guide also defines BCP (bus or coach stop in a private location), SDA (set down area), LCE, LCB and LPL (lift or
cable car entrance, area and platform); none of them is in the file today, but they load if they appear. A code
outside these 23 (`STOP_TYPES`), or an empty one, fails the load before the table is replaced, so last week's table
is kept. `BusStopType`, for on-street bus stops only:
MKD marked point, CUS custom and practice (unmarked), HAR hail and ride, FLX flexible zone.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import http

TABLE = "naptan_stops"
URL = "https://naptan.api.dft.gov.uk/v1/access-nodes?dataFormat=csv"
FILE_NAME = "Stops.csv"
UK = ZoneInfo("Europe/London")
MINIMUM_ROWS = 300_000
HEADER = [
    "ATCOCode", "NaptanCode", "PlateCode", "CleardownCode", "CommonName", "CommonNameLang", "ShortCommonName",
    "ShortCommonNameLang", "Landmark", "LandmarkLang", "Street", "StreetLang", "Crossing", "CrossingLang", "Indicator",
    "IndicatorLang", "Bearing", "NptgLocalityCode", "LocalityName", "ParentLocalityName", "GrandParentLocalityName",
    "Town", "TownLang", "Suburb", "SuburbLang", "LocalityCentre", "GridType", "Easting", "Northing", "Longitude",
    "Latitude", "StopType", "BusStopType", "TimingStatus", "DefaultWaitTime", "Notes", "NotesLang",
    "AdministrativeAreaCode", "CreationDateTime", "ModificationDateTime", "RevisionNumber", "Modification", "Status",
]
KEEP = {
    "ATCOCode": "atco_code",
    "CommonName": "common_name",
    "LocalityName": "locality_name",
    "Easting": "easting",
    "Northing": "northing",
    "Longitude": "longitude",
    "Latitude": "latitude",
    "StopType": "stop_type",
    "BusStopType": "bus_stop_type",
    "AdministrativeAreaCode": "administrative_area_code",
    "ModificationDateTime": "modification_datetime",
    "Status": "status",
}
COLUMNS = list(KEEP.values())
STOP_TYPES = frozenset({
    "BCT", "BCS", "BCQ", "BCE", "BST", "RSE", "RLY", "RPL", "TMU", "MET", "PLT", "FTD", "FER", "FBT", "AIR", "GAT",
    "TXR", "STR", "BCP", "SDA", "LCE", "LCB", "LPL",
})
_TYPES = {"easting": "INT64", "northing": "INT64", "longitude": "FLOAT64", "latitude": "FLOAT64"}
SCHEMA = [(c, _TYPES.get(c, "STRING")) for c in COLUMNS]
_INDEX = [HEADER.index(h) for h in KEEP]
_EASTING, _NORTHING = COLUMNS.index("easting"), COLUMNS.index("northing")
_LONGITUDE, _LATITUDE = COLUMNS.index("longitude"), COLUMNS.index("latitude")
_STOP_TYPE = COLUMNS.index("stop_type")
_WHOLE = re.compile(r"[0-9]+")


def _today() -> date:
    return datetime.now(UK).date()


def edition() -> str:
    return _today().isoformat()


def rows(lines: Iterable[str], *, minimum: int | None = None) -> Iterator[list[str]]:
    """The kept columns of every stop row, checked. The row count is checked after the last row."""
    minimum = MINIMUM_ROWS if minimum is None else minimum
    where = "NaPTAN stops"
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), HEADER, where=where)
    codes: set[str] = set()
    for raw in reader:
        if not raw:
            continue
        if len(raw) != len(HEADER):
            raise ValueError(f"{where} line {reader.line_num}: {len(raw)} cells, the header has {len(HEADER)}")
        row = [raw[i] for i in _INDEX]
        code = row[0]
        if not code:
            raise ValueError(f"{where} line {reader.line_num}: no ATCOCode")
        if code in codes:
            raise ValueError(f"{where}: repeated ATCOCode {code}")
        codes.add(code)
        place = f"{where} line {reader.line_num} ({code})"
        for i in (_EASTING, _NORTHING):
            row[i] = row[i].strip()
            if row[i] and not _WHOLE.fullmatch(row[i]):
                raise ValueError(f"{place}: {HEADER[_INDEX[i]]} {row[i]!r} is not a whole number")
        if row[_EASTING] in ("0", "") or row[_NORTHING] in ("0", ""):
            row[_EASTING] = row[_NORTHING] = ""
        if row[_STOP_TYPE] not in STOP_TYPES:
            raise ValueError(f"{place}: StopType {row[_STOP_TYPE]!r} is not a code in the NaPTAN schema guide")
        for i in (_LONGITUDE, _LATITUDE):
            checks.number(row[i], where=f"{place}: {HEADER[_INDEX[i]]}")
        yield row
    if len(codes) < minimum:
        raise ValueError(f"{where}: only {len(codes)} rows, expected at least {minimum}; the file looks truncated")


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    source = http.download(URL, workdir / FILE_NAME, headers=http.BROWSER_HEADERS)
    target = workdir / f"{TABLE}.csv"
    with source.open(newline="", encoding="utf-8") as raw, target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(rows(raw))
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
