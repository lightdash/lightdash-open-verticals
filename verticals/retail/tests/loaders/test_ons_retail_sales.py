from pathlib import Path
from unittest.mock import ANY

import pytest

from loaders.sources.ons_retail_sales import parse

FIXTURE = Path(__file__).parent.parent / "fixtures" / "drsi_sample.csv"


def text() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def drop_rows(source: str, labels: list[str]) -> str:
    return "\n".join(line for line in source.splitlines()
                     if not any(line.startswith(f'"{label}"') for label in labels)) + "\n"


def test_parse_keeps_only_monthly_rows_with_values():
    rows, meta = parse(text())
    assert meta == {"release_date": "2026-11-20", "next_release": "18 December 2026"}
    assert {r[3] for r in rows} == {"2025 NOV", "2025 DEC", "2026 SEP", "2026 OCT"}
    assert ["J4MC", ANY, "%", "2026 OCT", "2026-10-01", "29.3"] in rows
    assert all(r[5] != "" for r in rows)


def test_pound_series_carry_the_pound_sign_in_their_unit():
    rows, _ = parse(text())
    assert ["JE2J", "Internet retail sales, £ millions. All retailing", "£m", "2025 DEC", "2025-12-01", "3288.0"] in rows


def test_missing_required_series_fails_by_id():
    with pytest.raises(ValueError, match="J4MC"):
        parse(text().replace("J4MC", "ZZZZ"))


def test_stale_file_under_a_new_release_date_fails():
    with pytest.raises(ValueError, match="before the release date"):
        parse(drop_rows(text(), ["2026 SEP", "2026 OCT"]))


def test_non_numeric_cell_fails():
    with pytest.raises(ValueError, match="not a plain number"):
        parse(text().replace('"29.3"', '"n/a"'))


def test_file_without_a_release_date_fails():
    with pytest.raises(ValueError, match="Release Date"):
        parse(drop_rows(text(), ["Release Date"]))
