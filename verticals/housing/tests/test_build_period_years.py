"""The build period fact takes its single-year columns from the staged table, so a new Valuation
Office edition (which adds a `bp_<year>` column) flows through without an edit. The dbt test
fct_dwellings_by_build_period_keeps_every_count proves no column is dropped in the warehouse."""
import re
from pathlib import Path

MODEL = Path(__file__).resolve().parents[1] / "dbt" / "models" / "marts" / "fct_dwellings_by_build_period.sql"


def test_no_hard_coded_year_in_the_build_period_fact():
    sql = MODEL.read_text()
    code = "\n".join(line for line in sql.splitlines() if not line.lstrip().startswith("--"))
    # Range columns such as bp_2000_2008 are fixed by the publisher; a bare year after 2008 is not.
    years = [int(y) for y in re.findall(r"(?<![\w])(20\d\d)(?![\w])", code)]
    assert not [y for y in years if y > 2008], f"hard-coded years in {MODEL.name}: {years}"
    assert "get_columns_in_relation" in code, "the single-year columns must be read from the staged table"
