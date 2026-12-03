import json
from pathlib import Path

import pytest

from loaders.sources.yc_companies import SCHEMA, parse

FIXTURE = json.loads((Path(__file__).parent.parent / "fixtures" / "yc_companies.json").read_text())
COLUMNS = [name for name, _ in SCHEMA]


def test_every_company_gives_one_row_with_every_column():
    rows = parse(FIXTURE)
    assert len(rows) == len(FIXTURE)
    assert all(len(row) == len(COLUMNS) for row in rows)


def test_lists_are_joined_and_flags_are_true_or_false():
    row = dict(zip(COLUMNS, parse(FIXTURE)[0]))
    assert " | " in row["tags"]
    assert row["is_hiring"] in ("true", "false")
    assert row["launched_at"].endswith("+00:00")


def test_former_names_are_kept():
    renamed = [c for c in FIXTURE if c["former_names"]][0]
    row = dict(zip(COLUMNS, parse([renamed])[0]))
    assert row["former_names"].split(" | ")[0] == renamed["former_names"][0]


def test_a_company_without_a_batch_stops_the_load():
    with pytest.raises(ValueError, match="no batch"):
        parse([{**FIXTURE[0], "batch": ""}])


def test_a_team_size_that_is_not_a_whole_number_stops_the_load():
    with pytest.raises(ValueError, match="whole number"):
        parse([{**FIXTURE[0], "team_size": "about 10"}])
