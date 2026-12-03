"""What the Ministry of Housing, Communities and Local Government loaders share.

The council tax levels, net additional dwellings and house building loaders all read OpenDocument workbooks from the
same publisher, so the pieces they have in common live here: financial year labels, the area level of a row from its
code, headings compared without case or line breaks, and the per-period floor of local authorities with a value.
"""

from __future__ import annotations

import re

from loaders import checks, sheets

AUTHORITY_CODE = r"E0[6-9][0-9]{6}"

# Group rows the ministry puts among the authorities. They have no code and are totals of other rows.
GROUP_NAMES = {"Unitary Authorities", "London Boroughs", "Metropolitan Districts", "Shire Districts",
               "Non-metropolitan Districts"}

# Every name that appears with no ONS code in the real workbooks apart from England and the group rows, decided one by
# one. Found by reading tables 122, 123, 253 and 253a in full on 26 November 2026. The sheets give no class for these
# rows, so the decisions come from the names and from where the rows sit: a name that has an ONS code in other periods
# or is a district or unitary authority is a council; a name that appears only in the first ten years (to 1989-90), or
# beside a coded council of the same name in the same sheet, is read as a new-town development corporation.
CODELESS_LEVEL = {
    "council_no_code": "local_authority",  # a council that was abolished or had no code in that period (pre-1996/98 districts)
    "new_town_body": "other",  # development corporation listed beside or instead of the council (inferred)
    "upper_tier_body": "other",  # the Greater London Council, abolished in 1986
    "unclear": "other",  # cannot be told from the sheet; kept out of local authority sums
}
CODELESS = {name: category for category, names in {
    "council_no_code": [
        "Bath", "Beverley", "Blackburn", "Blackpool", "Boothferry", "Bournemouth", "Bracknell Forest", "Brighton", "Bristol",
        "Cleethorpes", "Darlington", "Derby", "East Yorkshire", "Gillingham", "Glanford", "Great Grimsby", "Halton",
        "Harrogate", "Hartlepool", "Hereford", "Holderness", "Hove", "Kingston upon Hull", "Kingswood", "Langbaurgh-on-Tees",
        "Leicester", "Leominster", "Luton", "Malvern Hills", "Medina", "Middlesbrough", "Milton Keynes", "Newbury",
        "Northavon", "Nottingham", "Peterborough", "Plymouth", "Poole", "Portsmouth", "Reading", "Rochester upon Medway",
        "Rutland", "Ryedale", "Scunthorpe", "Selby", "Slough", "South Herefordshire", "South Wight", "Southampton",
        "Southend-on-Sea", "Stockton-on-Tees", "Stoke-on-Trent", "Thamesdown", "The Wrekin", "Thurrock", "Torbay",
        "Wansdyke", "Warrington", "Windsor and Maidenhead", "Wokingham", "Woodspring", "York",
    ],
    "new_town_body": [
        "Aycliffe", "Basildon", "Bracknell", "Central Lancashire", "Harlow", "Northampton", "Peterlee", "Redditch",
        "Runcorn", "Skelmersdale", "Washington",
    ],
    "upper_tier_body": ["Greater London Council"],
    "unclear": ["Telford"],
}.items() for name in names}

_CODE_LEVELS = {"E92": "england", "E10": "county", "E11": "county", "E12": "region",
                "E06": "local_authority", "E07": "local_authority", "E08": "local_authority", "E09": "local_authority"}


def show_year(start: int) -> str:
    """`2025` -> `2025-26`; `1999` -> `1999-00`."""
    return f"{start}-{str(start + 1)[2:]}"


def financial_year(label: str) -> str:
    """`1999 to 2000` -> `1999-00`; two years that are not consecutive raise."""
    match = re.fullmatch(r"([0-9]{4}) to ([0-9]{4})", label)
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise ValueError(f"{label!r} is not a financial year of two consecutive years")
    return f"{match.group(1)}-{match.group(2)[2:]}"


def year_start(label: str) -> int:
    """The first calendar year of a label like `2025-26`; raises unless the two years are consecutive."""
    match = re.fullmatch(r"([0-9]{4})-([0-9]{2})", label)
    if not match or int(match.group(2)) != (int(match.group(1)) + 1) % 100:
        raise ValueError(f"{label!r} is not a financial year of two consecutive years")
    return int(match.group(1))


def heading(text) -> str:
    """A column heading for comparison: note markers stripped, case, spaces and line breaks ignored."""
    return " ".join(sheets.clean(text).split()).casefold()


def expect_heading(rows, row: int, col: int, text: str, *, where: str) -> None:
    """Like `sheets.expect`, but case, repeated spaces and line breaks do not matter (the publisher varies them by year)."""
    found = sheets.clean(rows[row][col]) if row < len(rows) and col < len(rows[row]) else ""
    if heading(found) != heading(text):
        raise ValueError(f"{where}: expected {text!r} at {sheets.cell_ref(row, col)}, found {found!r}; the layout has moved")


def expect_contains(rows, row: int, col: int, text: str, *, where: str) -> str:
    """The cleaned cell text, raising naming `where` and the cell unless it contains `text`."""
    found = sheets.clean(rows[row][col]) if row < len(rows) and col < len(rows[row]) else ""
    if text not in found:
        raise ValueError(f"{where}: expected text containing {text!r} at {sheets.cell_ref(row, col)}, found {found!r}; the layout has moved")
    return found


def area_level(code: str, name: str) -> str:
    """`local_authority`, `county`, `region`, `england` or `other` for one row, from its ONS code, else from its name.

    A code decides by its prefix (E92 England, E10 and E11 counties, E12 regions, E06 to E09 local authorities); a code
    with any other prefix raises. A row with no code is England, a group row (see GROUP_NAMES) or a name in the explicit
    CODELESS table. Any other name with no code raises, whether or not the row has a publisher code.
    """
    if code:
        level = _CODE_LEVELS.get(code[:3]) if re.fullmatch(r"E[0-9]{8}", code) else None
        if level is None:
            raise ValueError(f"unknown area code {code!r} on {name!r}: not an England code this loader knows")
        return level
    if name == "England":
        return "england"
    if name in GROUP_NAMES:
        return "other"
    if name in CODELESS:
        return CODELESS_LEVEL[CODELESS[name]]
    raise ValueError(f"{name!r} has no ONS code and is not England, a known group row or a name in CODELESS, so its area level "
                     f"is not decided; add it with a category")


def check_period_values(valued: dict[str, set[str]], *, minimum: int, where: str) -> None:
    """Every period must have a value for at least `minimum` local authority codes; `valued` maps period to those codes."""
    for period, codes in sorted(valued.items()):
        checks.check_minimum(codes, AUTHORITY_CODE, minimum=minimum, where=f"{where} {period}", what="local authority value")
