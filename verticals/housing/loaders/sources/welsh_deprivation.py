"""Welsh Index of Multiple Deprivation 2025: index and domain ranks for 2021 neighbourhoods (LSOAs) in Wales.

Welsh Government publishes the index on a page per edition, `https://www.gov.wales/welsh-index-multiple-deprivation-2025`.
The ranks workbook is the one link on it ending `wimd-2025-index-and-domain-ranks-by-small-area.ods`; the link sits in a
folder named after the upload month (`2025-11`), which moves if the file is reissued, so it is read from the page each
run. There is no discovery API and the generic series address redirects to the latest analysis article, not to the data,
so the 2025 page is fixed here: a new edition will be a new page and needs a person to point the loader at it.

Two sheets are read and joined on the neighbourhood code:

  WIMD_2025_ranks              header on row 3: code, name, local authority name, the overall rank (`WIMD 2025`) and the
                               eight domain ranks (income, employment, health, education, access to services, housing,
                               community safety, physical environment). The 13th column is empty with a header of a space.
  Deciles_quintiles_quartiles  header on row 4: code, name, local authority name, the overall rank again, and its decile,
                               quintile, quartile and deprivation group.

Headers carry trailing spaces as published; `sheets.expect` compares them cleaned. Ranks and groups arrive as floats
(`570.0`) and load as whole numbers. Rank 1 and decile 1 are the most deprived. Only the overall index has a published
decile; domain ranks have ties. The deprivation group is not a quintile (1 is the most deprived 10%, 2 is 10 to 20%, 3 is
20 to 30%, 4 is 30 to 50%, 5 the least deprived 50%). Names are the Welsh Government's own (`Amlwch Port`), not the ONS
names, and there is no local authority code, so join on the neighbourhood code only. The index is relative within Wales
and must never be pooled with the English index. Scores are not loaded: the publisher says they are a stage in building
the index, not a product.

Guards: every header cell is checked and the cell after the last must be empty; every rank and group must be a whole
number; both sheets must list the same neighbourhoods, each once, with the same names and the same overall rank; and the
file must hold exactly the 1,917 Welsh 2021 neighbourhoods.

Edition label: `2025` and the file's `Last-Modified` date (`2025, 2025-11-26`), so a reissued file is loaded again.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import http

TABLE = "welsh_deprivation"
PAGE = "https://www.gov.wales/welsh-index-multiple-deprivation-2025"
YEAR = "2025"
FILE_NAME = "wimd-2025-index-and-domain-ranks-by-small-area.ods"
AREAS = {"W01": checks.LSOA_2021["W01"]}

RANKS_SHEET = "WIMD_2025_ranks"
RANKS_HEADER_ROW = 2  # row 3, counted from zero
RANKS_HEADER = [
    "LSOA code", "LSOA name (Eng)", "Local Authority name (Eng)", "WIMD 2025 ", "Income ", "Employment", "Health",
    "Education ", "Access to Services", "Housing", "Community Safety", "Physical Environment", " ",
]
GROUPS_SHEET = "Deciles_quintiles_quartiles"
GROUPS_HEADER_ROW = 3  # row 4
GROUPS_HEADER = [
    "LSOA code", "LSOA name (Eng)", "Local Authority name (Eng)", "WIMD 2025 overall rank ", "WIMD 2025 overall decile",
    "WIMD 2025 overall quintile", "WIMD 2025 overall quartile", "WIMD 2025 overall deprivation group",
]
RANK_COLUMNS = [
    "overall_rank", "income_rank", "employment_rank", "health_rank", "education_rank", "access_to_services_rank",
    "housing_rank", "community_safety_rank", "physical_environment_rank",
]
GROUP_COLUMNS = ["overall_decile", "overall_quintile", "overall_quartile", "overall_deprivation_group"]
COLUMNS = ["lsoa_code", "lsoa_name", "local_authority_name", *RANK_COLUMNS, *GROUP_COLUMNS]
SCHEMA = [(c, "STRING" if i < 3 else "INT64") for i, c in enumerate(COLUMNS)]

_HREF = re.compile(r"""href\s*=\s*["']([^"']+)["']""", re.IGNORECASE)


def file_url(html: str) -> str:
    """The absolute URL of the one link on the page whose file name is the ranks workbook's."""
    links = {urljoin(PAGE, href) for href in _HREF.findall(html)}
    matches = sorted(link for link in links if urlsplit(link).path.rsplit("/", 1)[-1] == FILE_NAME)
    if not matches:
        raise LookupError(f"{PAGE} has no link to {FILE_NAME}")
    if len(matches) > 1:
        raise LookupError(f"{PAGE} has {len(matches)} links to {FILE_NAME}: {matches}")
    return matches[0]


def ranks_url() -> str:
    return file_url(http.get_text(PAGE))


def edition() -> str:
    url = ranks_url()
    stamp = http.last_modified(url)
    if stamp is None:
        raise LookupError(f"{url} sent no Last-Modified date, so a reissue cannot be told apart")
    return f"{YEAR}, {stamp}"


def _whole(value, *, where: str) -> str:
    """A rank or group as whole-number text; floats such as 570.0 become 570. Anything else raises naming `where`."""
    if isinstance(value, bool):
        raise ValueError(f"{where}: {value!r} is not a whole number")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    text = sheets.clean(value)
    if re.fullmatch(r"[0-9]+", text):
        return text
    raise ValueError(f"{where}: {value!r} is not a whole number")


def _table(rows, sheet: str, header_row: int, header: list[str]) -> dict[str, tuple[list[str], list[str]]]:
    """{code: (code, name and authority name, whole-number values)} for one sheet, its header checked."""
    for col, text in enumerate(header):
        sheets.expect(rows, header_row, col, text, where=sheet)
    sheets.expect(rows, header_row, len(header), "", where=sheet)
    width = sum(1 for h in header if sheets.clean(h))  # the ranks sheet's last header is a lone space
    found: dict[str, tuple[list[str], list[str]]] = {}
    for r, raw in enumerate(rows[header_row + 1:], start=header_row + 1):
        cells = list(raw) + [""] * (width - len(raw))
        if not any(sheets.clean(c) for c in raw):
            continue
        if any(sheets.clean(c) for c in raw[width:]):
            raise ValueError(f"{sheet} row {r + 1}: a value beyond the {width} header columns; the layout has moved")
        labels = [sheets.clean(c) for c in cells[:3]]
        code = labels[0]
        if not re.fullmatch(r"[EW]0[0-9]{7}", code):
            raise ValueError(f"{sheet} {sheets.cell_ref(r, 0)}: {code!r} is not a neighbourhood code")
        if code in found:
            raise ValueError(f"{sheet}: repeated neighbourhood code {code}")
        values = [_whole(cells[c], where=f"{sheet} {sheets.cell_ref(r, c)}") for c in range(3, width)]
        found[code] = (labels, values)
    return found


def read(file: Path, *, areas: Mapping[str, int] | None = None) -> list[list[str]]:
    """One row per neighbourhood, in the ranks sheet's order: labels, nine ranks, decile, quintile, quartile, group."""
    areas = AREAS if areas is None else areas
    ranks = _table(sheets.read_sheet(file, RANKS_SHEET), RANKS_SHEET, RANKS_HEADER_ROW, RANKS_HEADER)
    groups = _table(sheets.read_sheet(file, GROUPS_SHEET), GROUPS_SHEET, GROUPS_HEADER_ROW, GROUPS_HEADER)
    missing = sorted(set(ranks) - set(groups))
    if missing:
        raise ValueError(f"{len(missing)} neighbourhoods in {RANKS_SHEET} are not in {GROUPS_SHEET}, for example {missing[:3]}")
    extra = sorted(set(groups) - set(ranks))
    if extra:
        raise ValueError(f"{len(extra)} neighbourhoods in {GROUPS_SHEET} are not in {RANKS_SHEET}, for example {extra[:3]}")
    out = []
    for code, (labels, rank_values) in ranks.items():
        group_labels, group_values = groups[code]
        if group_labels != labels:
            raise ValueError(f"{code}: names differ between the sheets: {labels[1:]} and {group_labels[1:]}")
        if group_values[0] != rank_values[0]:
            raise ValueError(f"{code}: overall rank is {rank_values[0]} in {RANKS_SHEET} but {group_values[0]} in {GROUPS_SHEET}")
        out.append(labels + rank_values + group_values[1:])
    checks.check_area_counts(ranks, areas, where=RANKS_SHEET)
    return out


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    source = http.download(ranks_url(), workdir / FILE_NAME, headers=http.BROWSER_HEADERS)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(read(source))
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
