"""Northern Ireland's eleven councils (local government districts, LGDs) since April 2015, with their ONS codes.

Northern Irish publishers name councils rather than code them, in several spellings: upper case in the house price
statistics (`NEWRY, MOURNE AND DOWN`), title case in the housing statistics (`Newry, Mourne and Down`), sometimes with
"Council" appended. `code_for` turns any of these into the ONS code; an unknown name raises.
"""

from __future__ import annotations

import re

CODES = {
    "Antrim and Newtownabbey": "N09000001",
    "Armagh City, Banbridge and Craigavon": "N09000002",
    "Belfast": "N09000003",
    "Causeway Coast and Glens": "N09000004",
    "Derry City and Strabane": "N09000005",
    "Fermanagh and Omagh": "N09000006",
    "Lisburn and Castlereagh": "N09000007",
    "Mid and East Antrim": "N09000008",
    "Mid Ulster": "N09000009",
    "Newry, Mourne and Down": "N09000010",
    "Ards and North Down": "N09000011",
}


def _key(name: str) -> str:
    name = re.sub(r"\s+council$", "", " ".join(name.split()), flags=re.IGNORECASE)
    return re.sub(r"[^a-z]", "", name.lower().replace("&", "and"))


_BY_KEY = {_key(name): (code, name) for name, code in CODES.items()}


def code_for(name: str) -> tuple[str, str]:
    """(ONS code, standard name) for a council name in any of the publishers' spellings."""
    found = _BY_KEY.get(_key(name))
    if found is None:
        raise ValueError(f"{name!r} is not one of Northern Ireland's eleven councils")
    return found
