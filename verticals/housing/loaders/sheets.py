"""Reading and tidying spreadsheet downloads (xlsx and ods) into plain text rows.

`python-calamine` reads both formats quickly and, unlike pandas' default reader, copes with the
ODS files MHCLG publishes. Rows keep their sheet position (`skip_empty_area=False`) so that row
and column numbers match the file, counted from zero.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Collection, Iterator
from datetime import date, datetime
from pathlib import Path

from python_calamine import CalamineWorkbook

# Suppressed or missing in the source. These become empty, never zero.
MISSING = {"", "[x]", "[c]", "[z]", "[u]", "..", ":"}
NOTE = re.compile(r"\s*\[[^\]]*\]")
THOUSANDS = re.compile(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$")


def read_sheet(file: Path, sheet: str) -> list[list]:
    book = CalamineWorkbook.from_path(str(file))
    if sheet not in book.sheet_names:
        raise ValueError(f"{Path(file).name} has no sheet {sheet!r}; it has {book.sheet_names}")
    return book.get_sheet_by_name(sheet).to_python(skip_empty_area=False)


def read_workbook(file: Path) -> dict[str, list[list]]:
    """Every sheet of a workbook as {name: rows}, in file order, opening the file once.

    For workbooks with dozens of data sheets, where `read_sheet` per sheet would parse the file each time.
    """
    book = CalamineWorkbook.from_path(str(file))
    return {name: book.get_sheet_by_name(name).to_python(skip_empty_area=False) for name in book.sheet_names}


def clean(value) -> str:
    """Text for one cell: "" for missing markers and blanks, note markers stripped, numbers plain."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, int):
        return str(value)
    text = str(value).replace("\xa0", " ").strip()
    if text in MISSING:
        return ""
    text = NOTE.sub("", text).strip()
    return text.replace(",", "") if THOUSANDS.match(text) else text


def column_letters(col: int) -> str:
    """Spreadsheet column letters for a column counted from zero (0 is A, 17 is R)."""
    letters = ""
    n = col + 1
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def cell_ref(row: int, col: int) -> str:
    """A1-style reference for a cell counted from zero."""
    return f"{column_letters(col)}{row + 1}"


def expect(rows, row: int, col: int, text: str, *, where: str) -> None:
    """Raise ValueError naming `where` (the sheet) and the cell unless it holds `text`.

    Both sides are cleaned first, so edge spaces and note markers do not matter.
    """
    if row < 0 or col < 0:
        raise ValueError(f"{where}: cannot check a negative position (row {row}, column {col})")
    found = clean(rows[row][col]) if row < len(rows) and col < len(rows[row]) else ""
    if found != clean(text):
        raise ValueError(f"{where}: expected {text!r} at {cell_ref(row, col)}, found {found!r}; the layout has moved")


def expect_prefix(rows, row: int, col: int, prefix: str, *, where: str) -> None:
    """Raise ValueError naming `where` (the sheet) and the cell unless its text starts with `prefix`.

    For titles that end in a changing span of years. Both sides are cleaned first.
    """
    if row < 0 or col < 0:
        raise ValueError(f"{where}: cannot check a negative position (row {row}, column {col})")
    found = clean(rows[row][col]) if row < len(rows) and col < len(rows[row]) else ""
    if not found.startswith(clean(prefix)):
        raise ValueError(f"{where}: expected text starting {prefix!r} at {cell_ref(row, col)}, found {found!r}; the layout has moved")


def unpivot(
    rows,
    *,
    header_row: int,
    id_cols: list[int],
    value_name: str,
    period_name: str,
    period: str,
    ignore: Collection[str] = (),
) -> Iterator[list[str]]:
    """Turn a wide table (one column per period) into long data rows: id values, period, value.

    No header row is yielded; callers declare their own column names. `period` is a regular
    expression a cleaned period header must match in full (for example `\\d{4}`), so a new trailing
    period is picked up. A non-blank header outside `id_cols` that does not match, and is not
    listed in `ignore`, raises ValueError naming it (the table has grown a Notes or average column).
    Blank headers are skipped. Two headers that clean to the same period raise. `period_name` and
    `value_name` only label those errors.

    Pass only the table's own rows: footnote and total rows below it are the caller's to slice off.
    As a cheap guard, with two or more id columns a row that has only its first id filled and every
    value blank is taken to be a footnote and raises.
    """
    header = [clean(c) for c in rows[header_row]]
    skipped = {clean(h) for h in ignore}
    pattern = re.compile(period)
    periods: list[int] = []
    for i, name in enumerate(header):
        if not name or i in id_cols or name in skipped:
            continue
        if not pattern.fullmatch(name):
            raise ValueError(f"unexpected {period_name} header {name!r} in column {cell_ref(header_row, i)}: not a period and not ignored")
        if any(header[j] == name for j in periods):
            raise ValueError(f"duplicate {period_name} header {name!r} in column {cell_ref(header_row, i)}")
        periods.append(i)
    for number, raw in enumerate(rows[header_row + 1 :], start=header_row + 1):
        cells = [clean(c) for c in raw] + [""] * (len(header) - len(raw))
        if not any(cells):
            continue
        ids = [cells[i] for i in id_cols]
        if len(id_cols) > 1 and ids[0] and not any(ids[1:]) and not any(cells[i] for i in periods):
            raise ValueError(f"row {number + 1} looks like a footnote, not data ({ids[0]!r}); slice it off before unpivoting")
        for i in periods:
            yield ids + [header[i], cells[i]]


def write_csv(rows, target: Path) -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)
    return target
