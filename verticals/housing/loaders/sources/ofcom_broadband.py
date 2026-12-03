"""Ofcom Connected Nations: fixed broadband coverage by output area, all premises, newest release.

Ofcom publishes two releases a year (a spring update with a January snapshot, and the annual report with a
July snapshot) as web pages with no API or feed, so the newest is found by reading pages:

1. The reports index (`INDEX`) links its releases newest first. The release is the first link whose path
   contains `/coverage-and-speeds/connected-nations-` and not `planned-network-deployment` (the forward-looking
   reports share the prefix). Welsh-language copies (`/cy/...`) are skipped.
2. The release page links the zips itself (spring updates) or from a data downloads child page (annual
   reports, `.../connected-nations-20252/data-downloads-2025`). The zip is the link whose file name contains
   `fixed_broadband_coverage`; several links to one file are one match, two different files raise.
3. Inside the zip the member is the CSV whose name matches `*_fixed_oa_coverage_*` and not `*_res_*` (the
   residential-only file). Spring 2026 holds it in a subfolder; 2025 holds it in a zip inside the zip, so
   inner zips are searched too. Exactly one must match.

The file is CSV, UTF-8, CRLF, header on row 1, one row per output area (2021 census areas for England, Wales
and Northern Ireland, 2022 for Scotland): `E00`, `W00`, `S00` and `N20` codes, each once. Spring 2026 has
238,878 rows and 37 columns, loaded as published under `ons.raw_name` names: the area, `All Premises`,
`All Matched Premises`, 11 coverage shares, the same 11 as premises counts, then 6 download speed band shares
and the same 6 as counts. Shares are percentages to one decimal place. It is read as `utf-8-sig` because
Ofcom's postcode files carry a byte order mark and the output area file may too. The header is checked
exactly: the 2025 annual file called column 12 `% of premises below the USO` where Spring 2026 says
`% of premises unable to receive decent broadband from fixed or FWA`, so a renamed column stops the load
rather than shifting a raw name.

Denominator (worked out on the Spring 2026 file, 28 November 2026): every published share equals its count
divided by `All Premises`, times 100, rounded to one decimal place. Of 238,878 rows times 17 shares, all
4,060,926 reproduce from `All Premises` and none from `All Matched Premises` alone. The two differ on 22,364
rows; on those the share matches `All Premises` only (for example `W00000001`: 210 premises, 208 matched,
136 with superfast, published 64.8%; 136 / 210 = 64.76%, 136 / 208 = 65.38%). So shares rebuilt for a
larger area are the summed count over summed `All Premises`.

Edition label: the release page's title and the `YYYYMM` snapshot month that starts the zip name
(`Connected Nations update: Spring 2026, 202601`), so the About page names the publication as Ofcom's terms
of use ask.
"""

from __future__ import annotations

import csv
import html
import re
import shutil
import zipfile
from collections.abc import Iterable, Iterator, Mapping
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import http, ons

TABLE = "ofcom_broadband_coverage"
INDEX = "https://www.ofcom.org.uk/phones-and-broadband/coverage-and-speeds/infrastructure-research"
RELEASE = "/coverage-and-speeds/connected-nations-"
NOT_RELEASE = "planned-network-deployment"
CHILD = "data-downloads"
ZIP_NAME = "fixed_broadband_coverage"
MEMBER = "*_fixed_oa_coverage_*"
NOT_MEMBER = "*_res_*"
ENCODING = "utf-8-sig"
# A little under the published Spring 2026 counts (E00 178,559, W00 10,274, S00 46,265, N20 3,780), so a
# truncated file stops the load but a few areas gaining or losing premises do not.
MINIMUM = {"E00": 175_000, "W00": 10_000, "S00": 45_000, "N20": 3_700}

_MEASURES = [
    ("SFBB availability (% premises)", "Number of premises with SFBB availability"),
    ("UFBB (100Mbit/s) availability (% premises)", "Number of premises with UFBB (100Mbit/s) availability"),
    ("UFBB availability (% premises)", "Number of premises with UFBB availability"),
    ("Gigabit availability (% premises)", "Number of premises with Gigabit availability"),
    *[(f"% of premises unable to receive {s}", f"Number of premises unable to receive {s}")
      for s in ("2Mbit/s", "5Mbit/s", "10Mbit/s", "30Mbit/s", "decent broadband from fixed or FWA")],
    ("% of premises with NGA", "Number of premises with NGA"),
    ("% of premises able to receive decent broadband from FWA", "Number of premises able to receive decent broadband from FWA"),
]
_BANDS = ["30<300Mbit/s", ">=300Mbit/s", "0<2Mbit/s", "2<5Mbit/s", "5<10Mbit/s", "10<30Mbit/s"]
HEADER = [
    "output_area", "All Premises", "All Matched Premises",
    *[share for share, _ in _MEASURES], *[count for _, count in _MEASURES],
    *[f"% of premises with {b} download speed" for b in _BANDS],
    *[f"Number of premises with {b} download speed" for b in _BANDS],
]
COLUMNS = [ons.raw_name(h) for h in HEADER]
if len(set(COLUMNS)) != len(COLUMNS):
    raise ValueError("two Ofcom headers give the same raw column name")
_SHARES = {i for i, h in enumerate(HEADER) if "%" in h}
SCHEMA = [(c, "STRING" if i == 0 else "FLOAT64" if i in _SHARES else "INT64") for i, c in enumerate(COLUMNS)]
_CODE = re.compile(r"[A-Z][0-9]{8}")
_WHOLE = re.compile(r"[0-9]+")
_HREF = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_SNAPSHOT = re.compile(r"(\d{6})_")


def _links(page: str, base: str) -> list[str]:
    """Every link on `page` as an absolute URL, in page order, without Welsh-language (`/cy/`) copies."""
    found = [urljoin(base, html.unescape(href)) for href in _HREF.findall(page)]
    return [url for url in found if not urlsplit(url).path.startswith("/cy/")]


def _file_name(url: str) -> str:
    return PurePosixPath(urlsplit(url).path).name


def newest_release() -> str:
    """URL of the first release linked from the reports index (see the module docstring)."""
    for url in _links(http.get_text(INDEX), INDEX):
        path = urlsplit(url).path
        if RELEASE in path and NOT_RELEASE not in path:
            return url
    raise LookupError(f"{INDEX} links no page containing {RELEASE!r} (other than {NOT_RELEASE})")


def _zips(page: str, base: str) -> list[str]:
    """The distinct fixed broadband coverage zip links on a page, in page order."""
    found: list[str] = []
    for url in _links(page, base):
        name = _file_name(url)
        if name.lower().endswith(".zip") and ZIP_NAME in name and url not in found:
            found.append(url)
    return found


def find_zip(release: str) -> tuple[str, str]:
    """(zip URL, report title) for a release page, looking on the page and then on its data downloads pages."""
    page = http.get_text(release)
    match = _TITLE.search(page)
    title_text = " ".join(html.unescape(match.group(1)).split()) if match else ""
    if not title_text:
        raise LookupError(f"{release} has no title")
    found = _zips(page, release)
    if not found:
        prefix = urlsplit(release).path.rstrip("/") + "/"
        children = []
        for url in _links(page, release):
            path = urlsplit(url).path
            if path.startswith(prefix) and CHILD in path and url not in children:
                children.append(url)
        for child in children:
            found += [url for url in _zips(http.get_text(child), child) if url not in found]
    if not found:
        raise LookupError(f"no zip named *{ZIP_NAME}* on {release} or its {CHILD} pages")
    if len(found) > 1:
        raise LookupError(f"{len(found)} different *{ZIP_NAME}* zips for {release}: {found}")
    return found[0], title_text


def edition() -> str:
    url, title = find_zip(newest_release())
    name = _file_name(url)
    snapshot = _SNAPSHOT.match(name)
    if not snapshot:
        raise ValueError(f"zip name {name!r} does not start with a YYYYMM snapshot month")
    return f"{title}, {snapshot.group(1)}"


def _is_member(name: str) -> bool:
    base = PurePosixPath(name).name
    return base.lower().endswith(".csv") and fnmatch(base, MEMBER) and not fnmatch(base, NOT_MEMBER)


def extract_member(zip_path: Path, workdir: Path) -> Path:
    """Stream the one all-premises output area CSV out of `zip_path` (or a zip inside it) into `workdir`."""
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    found: list[tuple[Path, str]] = []
    inner_zips: list[Path] = []
    with zipfile.ZipFile(zip_path) as outer:
        for info in outer.infolist():
            if info.is_dir():
                continue
            if _is_member(info.filename):
                found.append((Path(zip_path), info.filename))
            elif info.filename.lower().endswith(".zip"):
                inner = workdir / f"inner_{len(inner_zips)}_{PurePosixPath(info.filename).name}"
                with outer.open(info) as source, inner.open("wb") as target:
                    shutil.copyfileobj(source, target)
                inner_zips.append(inner)
    for inner in inner_zips:
        with zipfile.ZipFile(inner) as z:
            found += [(inner, i.filename) for i in z.infolist() if not i.is_dir() and _is_member(i.filename)]
    if len(found) != 1:
        raise LookupError(f"{zip_path.name}: {len(found)} CSVs named {MEMBER} (not {NOT_MEMBER}), expected 1: {[n for _, n in found]}")
    container, name = found[0]
    target = workdir / PurePosixPath(name).name
    with zipfile.ZipFile(container) as z, z.open(name) as source, target.open("wb") as out:
        shutil.copyfileobj(source, out)
    return target


def rows(lines: Iterable[str], *, minimum: Mapping[str, int] | None = None) -> Iterator[list[str]]:
    """Every data row of the output area file, checked, values unchanged. Area counts are checked after the last row."""
    minimum = MINIMUM if minimum is None else minimum
    where = "Ofcom output area coverage"
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), HEADER, where=where)
    codes: set[str] = set()
    for row in reader:
        if not row:
            continue
        if len(row) != len(HEADER):
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {len(HEADER)}")
        code = row[0]
        if not _CODE.fullmatch(code):
            raise ValueError(f"{where} line {reader.line_num}: {code!r} is not an output area code")
        if code in codes:
            raise ValueError(f"{where}: repeated output area {code}")
        codes.add(code)
        for i in range(1, len(HEADER)):
            value = row[i]
            if i in _SHARES:
                checks.number(value, where=f"{where} line {reader.line_num} ({code}): {HEADER[i]}")
            elif value and not _WHOLE.fullmatch(value):
                raise ValueError(f"{where} line {reader.line_num} ({code}): {HEADER[i]} {value!r} is not a whole number")
        yield row
    checks.check_area_counts(codes, {}, where=where, allow=minimum.keys())
    for prefix, least in minimum.items():
        checks.check_minimum(codes, prefix + r"\d{6}", minimum=least, where=where, what=f"{prefix} output area")


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    url, _ = find_zip(newest_release())
    archive = http.download(url, workdir / _file_name(url), headers=http.BROWSER_HEADERS)
    source = extract_member(archive, workdir / "unzipped")
    target = workdir / f"{TABLE}.csv"
    with source.open(newline="", encoding=ENCODING) as raw, target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(rows(raw))
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
