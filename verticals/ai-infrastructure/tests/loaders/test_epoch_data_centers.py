import io
import zipfile

import pytest

from loaders.sources import epoch_data_centers as centres


def table(columns, rows):
    header = list(columns.values())
    lines = [",".join(f'"{h}"' for h in header)]
    for row in rows:
        values = {h: "" for h in header}
        values.update(row)
        lines.append(",".join(f'"{values[h]}"' for h in header))
    return "\n".join(lines)


def zipped(centre_rows, timeline_rows):
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w") as archive:
        archive.writestr("data_centers.csv", table(centres.CENTERS_COLUMNS, centre_rows))
        archive.writestr("data_center_timelines.csv", table(centres.TIMELINES_COLUMNS, timeline_rows))
    return blob.getvalue()


@pytest.fixture(autouse=True)
def small_minimum(monkeypatch):
    monkeypatch.setattr(centres, "MINIMUM_DATA_CENTERS", 1)


def test_reads_data_centres_and_timelines():
    listed, timelines = centres.read(zipped([{"Name": "Colossus 2", "Owner": "SpaceXAI #confident", "Current power (MW)": "1246"}],
                                            [{"Data center": "Colossus 2", "Date": "2025-10-19", "Power (MW)": "323.0"}]))
    assert listed[0][0] == "Colossus 2" and listed[0][1] == "SpaceXAI #confident"
    assert timelines[0][:2] == ["Colossus 2", "2025-10-19"]


def test_a_timeline_for_an_unlisted_data_centre_stops_the_load():
    with pytest.raises(ValueError, match="not listed"):
        centres.read(zipped([{"Name": "A"}], [{"Data center": "B", "Date": "2025-01-01"}]))


def test_the_same_date_twice_stops_the_load():
    with pytest.raises(ValueError, match="repeated key"):
        centres.read(zipped([{"Name": "A"}], [{"Data center": "A", "Date": "2025-01-01"}, {"Data center": "A", "Date": "2025-01-01"}]))


def test_a_bad_date_or_number_stops_the_load():
    with pytest.raises(ValueError, match="not a date"):
        centres.read(zipped([{"Name": "A"}], [{"Data center": "A", "Date": "early 2026"}]))
    with pytest.raises(ValueError, match="not a plain number"):
        centres.read(zipped([{"Name": "A", "Current power (MW)": "about 300"}], []))


def test_a_short_list_stops_the_load(monkeypatch):
    monkeypatch.setattr(centres, "MINIMUM_DATA_CENTERS", 2)
    with pytest.raises(ValueError, match="truncated"):
        centres.read(zipped([{"Name": "A"}], []))
