"""Turn the CDRC retail centre downloads into the small CSV files in `data/cdrc/`, which the loader reads.

The CDRC files sit behind a free login on https://data.geods.ac.uk/dataset/retail-centre-boundaries-and-open-indicators,
so a weekly job cannot fetch them. They are fixed snapshots (boundaries 2021, typology and indicators 2022), so they
were downloaded once and this script keeps only what the models use. The boundary GeoPackage is 70 MB; only each
centre's attributes and a point inside it are kept.

Run it with the unpacked downloads in one folder (any layout; files are found by name):

    uv run --no-project --with shapely --with pyproj python -I scripts/derive_cdrc_retail_centres.py <folder> data/cdrc

Inputs: `Retail_Boundaries_UK.gpkg`, `typology_2022.gpkg`, `rc_indicators_openupdated_2022.csv`,
`Classification_Hierarchy.csv` and `OA_Lookup_Table.csv`.

Licence: UK Open Government Licence v3.0. The data for this research have been provided by the Consumer Data Research
Centre, an ESRC data investment, under project ID CDRC 498-01, ES/L011840/1; ES/L011891/1.
"""

from __future__ import annotations

import csv
import sqlite3
import struct
import sys
from pathlib import Path


def _find(folder: Path, name: str) -> Path:
    found = [p for p in folder.rglob(name) if "__MACOSX" not in p.parts]
    if len(found) != 1:
        raise SystemExit(f"expected one {name} under {folder}, found {len(found)}")
    return found[0]


def _wkb(blob: bytes) -> bytes:
    """The WKB inside a GeoPackage geometry blob: skip the `GP` header and its envelope."""
    if blob[:2] != b"GP":
        raise ValueError("not a GeoPackage geometry")
    envelope = (blob[3] >> 1) & 0b111
    size = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[envelope]
    return blob[8 + size:]


def _number(value: float, places: int) -> str:
    text = f"{value:.{places}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def main(folder: Path, out: Path) -> None:
    from pyproj import Transformer
    from shapely import wkb

    out.mkdir(parents=True, exist_ok=True)
    to_wgs84 = Transformer.from_crs(27700, 4326, always_xy=True)

    with sqlite3.connect(_find(folder, "Retail_Boundaries_UK.gpkg")) as db:
        rows = db.execute("select RC_ID, RC_Name, Classification, Country, Region_NM, H3_count, Retail_N, Area_km2, geom "
                          "from Retail_Boundaries_UK order by RC_ID").fetchall()
    with (out / "retail_centres.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["rc_id", "rc_name", "classification", "country", "region", "h3_cells", "retail_units",
                         "area_km2", "latitude", "longitude"])
        for rc_id, name, classification, country, region, h3, units, area, geom in rows:
            point = wkb.loads(_wkb(geom)).representative_point()
            lon, lat = to_wgs84.transform(point.x, point.y)
            writer.writerow([rc_id, name, classification, country, region, int(h3), int(units), _number(area, 6),
                             _number(lat, 5), _number(lon, 5)])

    with sqlite3.connect(_find(folder, "typology_2022.gpkg")) as db:
        typology = db.execute("select RC_ID, supergroupID, supergroupName, groupID, groupName from typology_2022 order by RC_ID").fetchall()
    with (out / "typology_2022.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["rc_id", "supergroup_id", "supergroup_name", "group_id", "group_name"])
        writer.writerows(typology)

    names = {"RC_ID": "rc_id", "pctCloneTown": "clone_town_score", "vulnerabilityIndex": "supply_vulnerability_index",
             "onlineExposure": "online_exposure_index", "eResilience": "e_resilience_index",
             "Driving_AvgIMD": "drive_time_catchment_imd_score", "Walking_AvgIMD": "walking_catchment_imd_score"}
    with _find(folder, "rc_indicators_openupdated_2022.csv").open(encoding="utf-8-sig") as handle:
        indicators = sorted(csv.DictReader(handle), key=lambda r: r["RC_ID"])
    with (out / "indicators_2022.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(names.values())
        for row in indicators:
            writer.writerow([row["RC_ID"]] + [_number(float(row[k]), 4) if row[k] not in ("", "NA") else "" for k in list(names)[1:]])

    with _find(folder, "Classification_Hierarchy.csv").open(encoding="utf-8-sig") as handle:
        hierarchy = list(csv.DictReader(handle))
    with (out / "classification_hierarchy.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["hierarchy_order", "classification", "summary", "colour"])
        for order, row in enumerate(hierarchy, start=1):
            writer.writerow([order, row["Classification"], row["Summary"], row["Hex_Col"]])

    with _find(folder, "OA_Lookup_Table.csv").open(encoding="utf-8-sig") as handle:
        lookup = sorted(csv.DictReader(handle), key=lambda r: (r["RC_ID"], r["OA_CD"]))
    with (out / "output_area_lookup.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["rc_id", "output_area_code", "overlap_m2", "share_of_centre"])
        for row in lookup:
            writer.writerow([row["RC_ID"], row["OA_CD"], _number(float(row["Area_m2"]), 1), _number(float(row["Coverage"]) / 100, 5)])
    print(f"wrote {len(rows)} centres, {len(typology)} typology rows, {len(indicators)} indicator rows, {len(lookup)} output area links")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
