"""Checks shared by the loaders: repeated keys, period windows, row counts and plain numbers."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence

PLAIN_NUMBER = re.compile(r"-?\d+(\.\d+)?")

# 2021 LSOAs: the census 2021 geography every stage 3 neighbourhood file must be on (England E01, Wales W01).
LSOA_2021 = {"E01": 33_755, "W01": 1_917}


def check_unique(rows: Sequence[Sequence[str]], *, key: Sequence[int], label: str) -> None:
    """Raise on the first repeated key. `key` lists the column positions and `label` names them in the message."""
    seen = set()
    for row in rows:
        value = tuple(row[i] for i in key)
        if value in seen:
            raise ValueError(f"repeated key ({label}): {value}")
        seen.add(value)


def check_periods(periods: Sequence[int], *, noun: str, show: Callable[[int], str],
                  first: int | None = None, count: int | None = None,
                  newest_floor: int | None = None, release: str | None = None, tolerance: str = "") -> None:
    """Check sorted, distinct period numbers (months or years as integers) form a sensible window.

    `show` turns a number back into its label for messages and `noun` is "month" or "year".
    Raises for a wrong count (when `count` is given), a gap, a wrong first period (when `first` is given), and a
    newest period below `newest_floor` (when given), naming `release` and `tolerance`, so an old file
    under a new release date stops the load.
    """
    periods = sorted(set(periods))
    if count is not None and len(periods) != count:
        raise ValueError(f"data holds {len(periods)} {noun}s ({show(periods[0])} to {show(periods[-1])}), expected exactly {count}")
    for before, after in zip(periods, periods[1:]):
        if after != before + 1:
            raise ValueError(f"gap in the {noun}s between {show(before)} and {show(after)}")
    if first is not None and periods[0] != first:
        raise ValueError(f"series should start at {show(first)} but starts at {show(periods[0])}")
    if newest_floor is not None and periods[-1] < newest_floor:
        raise ValueError(f"newest {noun} {show(periods[-1])} is more than {tolerance} before the release date {release}")


def check_minimum(codes: Iterable[str], pattern: str, *, minimum: int, where: str, what: str) -> None:
    """Raise unless at least `minimum` of `codes` match `pattern` in full, so a truncated file cannot load."""
    found = sum(1 for code in codes if re.fullmatch(pattern, code))
    if found < minimum:
        raise ValueError(f"{where}: only {found} {what} rows, expected at least {minimum}; the file looks truncated")


def number(text: str, *, where: str) -> str:
    """`text` unchanged if it is blank or a plain decimal; otherwise raise naming `where` (nan, inf and exponents are refused)."""
    if text and not PLAIN_NUMBER.fullmatch(text):
        raise ValueError(f"{where}: {text!r} is not a plain number")
    return text


def check_header(found: Sequence[str], expected: Sequence[str], *, where: str) -> None:
    """Raise, naming `where`, the first 1-based position at which the header differs, and both texts.

    A header cut short shows `found` as '' at the missing position; an extra column shows `expected` as ''.
    """
    for position in range(1, max(len(found), len(expected)) + 1):
        got = found[position - 1] if position <= len(found) else ""
        want = expected[position - 1] if position <= len(expected) else ""
        if got != want:
            raise ValueError(f"{where}: header differs at position {position}: found {got!r}, expected {want!r}")


def check_area_counts(codes: Iterable[str], expected: Mapping[str, int], *, where: str, allow: Collection[str] = ()) -> None:
    """Raise unless the distinct codes, counted by three-character prefix, equal `expected` exactly.

    A prefix in neither `expected` nor `allow` raises; prefixes in `allow` are not counted.
    """
    counts = Counter(code[:3] for code in set(codes))
    for prefix in sorted(counts):
        if prefix not in expected and prefix not in allow:
            raise ValueError(f"{where}: {counts[prefix]} codes with unexpected prefix {prefix}")
    for prefix, want in expected.items():
        if counts.get(prefix, 0) != want:
            raise ValueError(f"{where}: {prefix}: {counts.get(prefix, 0)} distinct codes, expected {want}")
