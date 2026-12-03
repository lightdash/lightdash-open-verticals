"""Daily weather from Open-Meteo for twelve places, one in each region that ONS reports shop footfall for.

Open-Meteo's historical weather API serves ERA5 reanalysis (about 25 km) and ERA5-Land, from the Copernicus Climate
Change Service, a few days behind today. One request asks for every place from 1 January 2020, the start of the
card spending data, to two days ago; days Open-Meteo has not filled yet come back empty and are left out.

Raw columns: `place, region, weather_date, mean_temp_c, min_temp_c, max_temp_c, rain_mm, snow_cm, sunshine_hours`.
`rain_mm` is all precipitation, snow included, as water. `region` matches ONS's footfall region names.

Edition: today's date, so the weekly run always reloads and picks up the newest days.

Guards: one response per place, every value a number, each place at least 2,000 days, and the newest day no more
than ten days ago.

Licence: Creative Commons Attribution 4.0 (CC BY 4.0). Open-Meteo's free API is for non-commercial use, which this
showcase is.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.sources import http

URL = "https://archive-api.open-meteo.com/v1/archive"
TABLE = "weather_daily"
SCHEMA: Schema = [("place", "STRING"), ("region", "STRING"), ("weather_date", "DATE"), ("mean_temp_c", "FLOAT64"),
                  ("min_temp_c", "FLOAT64"), ("max_temp_c", "FLOAT64"), ("rain_mm", "FLOAT64"), ("snow_cm", "FLOAT64"),
                  ("sunshine_hours", "FLOAT64")]
FIRST_DAY = "2020-01-01"
MINIMUM_DAYS = 2000
STALE_AFTER_DAYS = 10
DAILY = ["temperature_2m_mean", "temperature_2m_min", "temperature_2m_max", "precipitation_sum", "snowfall_sum", "sunshine_duration"]

# (place, footfall region, latitude, longitude): the largest city in each region.
PLACES = [
    ("London", "London", 51.507, -0.128),
    ("Brighton", "South East", 50.823, -0.137),
    ("Bristol", "South West", 51.455, -2.588),
    ("Norwich", "East of England", 52.630, 1.297),
    ("Nottingham", "East Midlands", 52.954, -1.155),
    ("Birmingham", "West Midlands", 52.486, -1.890),
    ("Leeds", "Yorkshire and The Humber", 53.801, -1.549),
    ("Manchester", "North West", 53.481, -2.242),
    ("Newcastle", "North East", 54.978, -1.618),
    ("Cardiff", "Wales", 51.481, -3.179),
    ("Glasgow", "Scotland", 55.864, -4.252),
    ("Belfast", "Northern Ireland", 54.597, -5.930),
]


def _show(value, scale: float = 1.0) -> str:
    return f"{float(value) / scale:.2f}".rstrip("0").rstrip(".")


def parse_places(places: list[tuple], bodies: list[dict]) -> list[list[str]]:
    """Rows, one per place and day that has a mean temperature, from one response per place in `places` order."""
    if len(bodies) != len(places):
        raise ValueError(f"asked for {len(places)} places, got {len(bodies)} responses")
    rows = []
    for (place, region, _, _), body in zip(places, bodies):
        daily = body["daily"]
        for i, day in enumerate(daily["time"]):
            if daily["temperature_2m_mean"][i] is None:
                continue
            values = [daily[k][i] for k in DAILY]
            if any(v is None for v in values):
                continue
            mean, low, high, rain, snow, sun = values
            rows.append([place, region, day, _show(mean), _show(low), _show(high), _show(rain), _show(snow), _show(sun, 3600)])
    return rows


def check_coverage(rows: list[list[str]], *, newest_expected: str, minimum_days: int = MINIMUM_DAYS) -> None:
    days = defaultdict(set)
    for row in rows:
        days[row[0]].add(row[2])
    for place, seen in days.items():
        if len(seen) < minimum_days:
            raise ValueError(f"{place}: only {len(seen)} days, expected at least {minimum_days}")
        if max(seen) < newest_expected:
            raise ValueError(f"{place}: newest day {max(seen)} is older than {newest_expected}")


def edition() -> str:
    return date.today().isoformat()


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    today = date.today()
    params = {
        "latitude": ",".join(str(p[2]) for p in PLACES),
        "longitude": ",".join(str(p[3]) for p in PLACES),
        "start_date": FIRST_DAY,
        "end_date": (today - timedelta(days=2)).isoformat(),
        "daily": ",".join(DAILY),
        "timezone": "Europe/London",
    }
    response = requests.get(URL, params=params, timeout=http.TIMEOUT)
    response.raise_for_status()
    body = response.json()
    rows = parse_places(PLACES, body if isinstance(body, list) else [body])
    check_coverage(rows, newest_expected=(today - timedelta(days=STALE_AFTER_DAYS)).isoformat())
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
