import csv
from pathlib import Path

import pytest

from loaders.registry import Source, load_sources, write_seed

ROOT = Path(__file__).resolve().parents[2]

VALID = """
sources:
  - id: a
    name: A
    publisher: P
    url: https://example.org/a
    cadence: monthly
    licence: OGL v3.0
    attribution: ["Line one"]
    tables: [a]
    module: loaders.sources.a
    stage: 1
"""


def _write(tmp_path, text):
    path = tmp_path / "sources.yml"
    path.write_text(text)
    return path


def test_loads_three_stage_one_sources():
    sources = load_sources(ROOT / "sources.yml")
    assert [s.id for s in sources if s.stage == 1] == ["price_paid", "nspl", "uk_hpi"]


def test_every_source_has_attribution_and_tables():
    for source in load_sources(ROOT / "sources.yml"):
        assert source.attribution, source.id
        assert all(line.strip() for line in source.attribution), source.id
        assert source.tables, source.id


def test_returns_source_objects(tmp_path):
    (source,) = load_sources(_write(tmp_path, VALID))
    assert source == Source(
        id="a", name="A", publisher="P", url="https://example.org/a", cadence="monthly",
        licence="OGL v3.0", attribution=("Line one",), tables=("a",),
        module="loaders.sources.a", stage=1,
    )


def test_duplicate_id_raises_value_error(tmp_path):
    doubled = VALID + VALID.split("sources:\n", 1)[1]
    with pytest.raises(ValueError, match="duplicate source id: a"):
        load_sources(_write(tmp_path, doubled))


def test_unknown_key_raises_value_error(tmp_path):
    with pytest.raises(ValueError, match="unknown key"):
        load_sources(_write(tmp_path, VALID + "    colour: blue\n"))


def test_missing_key_raises_value_error(tmp_path):
    with pytest.raises(ValueError, match="missing key"):
        load_sources(_write(tmp_path, VALID.replace("    licence: OGL v3.0\n", "")))


def test_write_seed_joins_attribution_lines_on_one_line(tmp_path):
    (source,) = load_sources(_write(tmp_path, VALID.replace('["Line one"]', '["Line one", "Line two"]')))
    out = tmp_path / "seed.csv"
    write_seed([source], out)
    rows = list(csv.DictReader(out.open()))
    assert rows == [{
        "source_id": "a", "source_name": "A", "publisher": "P", "url": "https://example.org/a",
        "cadence": "monthly", "licence": "OGL v3.0", "attribution": "Line one | Line two",
        "table_name": "a", "stage": "1", "manual": "false",
    }]


def test_manual_defaults_to_false_and_is_read(tmp_path):
    (default,) = load_sources(_write(tmp_path, VALID))
    assert default.manual is False
    (manual,) = load_sources(_write(tmp_path, VALID + "    manual: true\n"))
    assert manual.manual is True


def test_seed_has_a_manual_column(tmp_path):
    (source,) = load_sources(_write(tmp_path, VALID + "    manual: true\n"))
    out = tmp_path / "seed.csv"
    write_seed([source], out)
    (row,) = csv.DictReader(out.open())
    assert row["manual"] == "true"
