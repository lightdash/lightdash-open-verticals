"""Ministry of Housing, Communities and Local Government planning application statistics, district planning authorities.

Two CSV files on the gov.uk page `government/statistical-data-sets/live-tables-on-planning-application-statistics`, found
through the gov.uk content API (see `govuk.py`) by the start of the attachment title:

  "District planning application statistics (PS1) - full dataset"   PS1_data_-_open_data_table__202606_.csv
  "District planning application statistics (PS2) - full dataset"   PS2_data_-_open_data_table__202606_.csv

The page also lists "last 4 quarters" extracts and the county matters files `CPS1` and `CPS2`; none of those is read. The
`YYYYMM` in the file name is the end of the newest quarter and changes every quarter (`202606` is April to June 2026); it
is the edition label. Both files must carry the same one. They become two raw tables, written only after both files have
been found, downloaded, read and checked: `planning_decisions` (PS1) and `planning_decisions_by_type` (PS2).

File format (both files): Windows-1252, not UTF-8 (the curly quotes in the PS1 note and `King’s Lynn and West Norfolk` are
bytes 0x91 and 0x92), CRLF, no BOM. Title rows come first and the number differs by file (PS1 has three, PS2 two), so the
header is found by its first heading cell, `Region`, and everything above it is dropped. Every data row has the full width
and there is no footer. The output is UTF-8. `..` (not collected or not applicable, mostly in the early years) becomes empty,
never zero. Every other count is a whole number (a negative or zero is possible and kept as it is).

Layout, the first four columns in both files: `Region`, `LPANM` (authority name), `LPACD` (authority code), `Quarter`.
`Quarter` is `YYYY Qn` with calendar quarters (`1996 Q2` is April to June). Region is one of the nine English regions or
`National Parks`. The publisher's names are kept lower case with underscores as `region, lpanm, lpacd, quarter`, followed by
one column added by the loader, `area_level` (below).

The publisher's data dictionary ("District Matters data dictionary", PDF on the same page) says the following. The PS1 form
collects summary counts of applications and related decisions each quarter; the PS2 form collects the decisions by
development type, by whether consent was granted or refused, and by the time taken. The local authority name and code are
those at the time of the reporting period.

PS1, table `planning_decisions`, every column kept (93 published, 94 loaded with `area_level`). Each is a count for the
quarter, from the dictionary unless stated:

  applications_at_beginning_of_the_quarter    applications on hand at the start of the quarter
  applications_received                       applications received in the quarter
  applications_decided                        applications decided in the quarter
  applications_withdrawn                      withdrawn, called in or turned away in the quarter
  applications_at_end_of_the_quarter          applications on hand at the end; not collected after 1 April 2014
  application_decisions_delegated             decisions delegated to officers
  applications_accompanied_by_an_environmental_statement   dictionary heading: "Decisions with an Environmental Statement"
  applications_accompanied_by_a_planning_performance_agreement_ppa   applications with a Planning Performance Agreement
  applications_given_an_extension_of_time     applications where an Extension of Time was made
  regulation_3, regulation_4                  decisions under regulation 3 or 4 of the Town and Country Planning General
                                              Regulations 1992
  determination_applications_received_applications_received, decisions_to_intervene
                                              both collected only before detailed permitted development figures began on
                                              1 April 2014
  pdr_<type>_prior_approval_not_required, pdr_<type>_granted, pdr_<type>_refused
                                              decisions on prior approval applications for permitted development rights
                                              (planning permission granted nationally by the General Permitted Development
                                              Order 2015, where the developer must still ask the authority to approve
                                              specified details). Three columns for each of 21 development types, from
                                              `large_householder_extension` to `all_others`. The publisher notes that the
                                              type shown as retail and sui generis to residential was redefined from
                                              1 October 2021, so the columns are not comparable across that date
  notifications                               dictionary heading "Decisions on notifications"
  certificates_of_lawful_development, certificates_of_appropriate_alternative_development,
  certificates_of_lawfulness_of_proposed_works_to_listed_buildings   counts of each certificate
  enforcement_notices_issued, stop_notices_served (excluding temporary), temporary_stop_notices_served (collected from
  1 July 2005), planning_contravention_notices_served, breach_of_condition_notices_served, enforcement_injunctions_granted,
  enforcement_injunctions_rejected (applications granted or refused by the High Court or County Court),
  enforcement_warning_notices_issued          enforcement activity
  f_year                                      financial year as text, written inconsistently (`1996-97` but `2004-5`); kept
                                              as published and never parsed

PS2, table `planning_decisions_by_type`, the file has 334 columns of which 62 are kept (below): reshaped to long, with the
columns `region, lpanm, lpacd, quarter, area_level, row_part, development_type, measure, value`. `measure` is `decisions` or
`granted`. `row_part` is `1` for every ordinary row and `1` and `2`, in file order, for the two rows of a known repeated
pair (below). The PS2 headings that carry a count of all decisions or of consents granted are

  Total decisions; <label> (all)       -> (development_type of <label>, decisions)
  Total granted; <label> (all)         -> (development_type of <label>, granted)

and `DEVELOPMENT_TYPES` below maps every `<label>` to a snake case name. There are 29 labels, so 58 columns, with the four
identifying columns. The dictionary describes "Total decisions" as the number of decisions made for that development type in
the quarter, and "Total granted" as the number granted. "all" means all applications, including those with a planning
performance agreement, an extension of time or an environmental impact assessment. Major development is ten or more homes
(or 0.5 hectares where the number is not known), 1,000 square metres of floor space or one hectare of site; minor
development for homes is one to nine homes on under one hectare, and for other uses under 1,000 square metres or one
hectare; `(other)` types are everything else. Permission in Principle and Technical Details Consent decisions are reported
from January to March 2020 and are also counted in the ordinary development type, so `major_technical_details_consent`,
`minor_technical_details_consent` and `minor_permission_in_principle` overlap the types above them. The four totals
(`grand_total`, `major_total`, `minor_total`, `other_total`) are the publisher's sums of the specific types; sum one set
or the other, never both.

Left out of PS2 (272 of 334): `Total refused` (decisions less granted), every count of decisions by time taken (within 5,
8, 10, 13, 16, 26 or 52 weeks, beyond 52 weeks, within maximum time, in time), all of them split into the applications with
and without planning performance agreements (`excluding PAs`, `PAs only`), the eight `major & minor <type> (all)` combined
decision counts (`COMBINED_LABELS`, sums of the major and the minor column) and `F_Year`. A heading that starts
`Total decisions;` or `Total granted;` and names a development type missing from `DEVELOPMENT_TYPES` and
`COMBINED_LABELS`, or that has a shape not listed above, stops the load, so a new development type cannot be dropped
silently.

Area level. `LPACD` mixes ONS codes with older codes (108 five-character or shorter ministry codes in PS1 such as `N0906`,
60 `H02000001`-style codes and many rows with the code `-` in PS2). The code is kept exactly as published. `area_level` is
decided by `area_level()`: an ONS code by its prefix (E06 to E09 `local_authority`, E26 `national_park`, E51
`development_corporation`, E10 and E11 `county`, E92 `england`; any other ONS prefix raises); any other code from the
`LEVEL_CODES` table, and a code `-` from the `LEVEL_NAMES_WITHOUT_CODE` table by name, both written out below. Anything
else raises. The old rows mean: `local_authority` for a council that was abolished before the file's end and reported on
its own; `development_corporation` for an urban development corporation planning authority; `national_park` for the
Broads Authority; `other` for a part of a district (the district's area inside a national park, or the district excluding
or before an urban development corporation) and for `North Devon Exmoor National Park` (North Devon's part inside
Exmoor), which cannot be added to the district's own row without double counting and whose relation to it the file does
not state. There is no authority-type column in the file, so the decisions come from the code and the name. The file
has no county or England rows (those are in the separate CPS files), so `county` and `england` are only produced for a
future ONS code.

Repeated rows (the real file disagrees with the recon notes, which saw one row with code `-`): PS1 lists Shepway
(`E07000112`) twice for each of 15 quarters, identical to the digit; the second copy is dropped, and only that code and name
may repeat, only identically, only once. PS2 has code `-` on 49 pairs of rows with the same name and quarter but different
numbers: `Birmingham pre Development Corporation` (34 quarters, 1979 to 1987) and `South Lakeland (within National Park
boundaires)` (15 quarters, 1996 to 1999; PS1 gives the two parts the codes `Q0932` and `U0931`). Both rows are kept as
published, their `area_level` is `other`, and nothing can tell the two rows apart in this table. Any other repeat of
the key (code, name, quarter), or a third copy of these, raises. The two rows of a known pair get `row_part` 1 and 2, so
(lpacd, lpanm, quarter, row_part, development_type, measure) is unique, and two identical rows of a pair raise as a true
duplicate. `row_part` is file order only: it does not identify which part is which. What the data shows (`ROW_PARTS`): the
34 Birmingham pairs (1979 to 1987) have a first row with the larger grand total decisions in 32 and the smaller in 2, and
the publisher does not say what the two parts are; the 15 South Lakeland pairs (1996 to 1999) are its areas inside two
national parks, and the first row is closest to the later code U0931 and the second to Q0932 in 14 of the 15 quarters
(the first is the larger in 14). Over all 49 pairs the first row is the larger in 46. PS1 has no such pairs, so
`planning_decisions` has no `row_part`.

Natural key: lpacd, lpanm, quarter (PS1), and with row_part, development_type and measure (PS2). Names are part of the key
because the code `-` is shared.

More guards (fix round 1):
  identities      within a quarter no local authority level code carries two names and no such name sits under two codes
                  (the code `-` and the other levels are left out; `IDENTITY_EXCEPTIONS`, empty, is the place for a
                  documented rename). The real files have none
  tie-out         per quarter, over the authorities with a value in both files, PS1 `applications decided` must equal PS2
                  `grand_total` decisions (`check_tie_out`). They agree exactly from 2014 Q2. From 1996 Q2 to 2014 Q1 (72
                  quarters) they differ, by -619 in 1996 Q2 to +34 in 2014 Q1, and each of those quarters is in
                  `TIE_OUT_EXCEPTIONS` with its measured difference, and a quarter must differ by exactly that amount
                  (a quarter outside the table by nothing). The cause was not found. 2010 Q2 shows how: summed over everything the files differ by 1,656, not because PS2 double counts
                  but because PS1 has `..` for six authorities (Stoke-on-Trent, Chesterfield, North Dorset, Worthing, St Albans,
                  Waltham Forest: 1,673 decisions in PS2) while eight others are one lower in PS2 (-17). Over the rows both
                  have, the difference is -17. At least 285 authorities must be common to both files in every quarter
                  (the real minimum is 292)
  one-sided       per quarter, the number of local authority level codes with a value in only one of the two files must
                  equal the count in `ONE_SIDED_AUTHORITIES` (none for a quarter outside it), because the tie-out only
                  compares rows both files have and a block of authorities missing from one file would hide there. Real
                  files: 29 quarters, 1996 Q2 to 1999 Q4 (92, 86 then 70 codes, mostly the code schemes that differ
                  between the files) and 2009 Q2 to 2012 Q3 (2 to 11; 6 in 2010 Q2, the six authorities PS1 leaves blank)
  totals          PS2 `grand_total` must equal `major_total + minor_total + other_total` on every row (it does on all 68,583),
                  and from 2000 Q1 `major_total` must equal its seven types (including `public_service_infrastructure_developments`),
                  `minor_total` its six and `other_total` its nine, exactly (the file has no rounding), for decisions and
                  granted, when the total is not blank or zero (a total over blank types raises; the real files have no such row from 2000 Q1); the
                  message names the row. Before 2000 Q1 the
                  types do not add up to the totals (about three rows in four to 1995, one in five in 1996, 3 to 4 per cent in 1997 to 1999),
                  for a reason the publisher does not give, so the rule starts in 2000 Q1 where the real data first ties
  encoding        a name or code containing `Ã`, `â€` or `Â` (UTF-8 read as Windows-1252) raises; a file that starts with a
                  UTF-8 byte order mark is rejected on purpose, not decoded
  PS1 headings    nine headings the models rely on (received, decided, withdrawn, delegated, three prior approval grants,
                  and so on) are checked by name, `REQUIRED_PS1`

Guards (nothing is replaced until both files pass):
  header cells    the first four headings, PS1's last heading `F_Year`, every kept PS2 heading, and no two headings that
                  normalise to the same column name
  width           a row with fewer or more cells than the header raises, naming the line
  values          a count that is not `..`, empty or a whole number raises, naming the line and heading
  categories      region must be one of the ten known values, the quarter label must parse, every code and name must have
                  an area level, and (PS2) every decisions or granted heading must have a mapping
  periods         quarters run without a gap from the first one the file starts with (1996 Q2 for PS1, 1979 Q2 for PS2)
  release         the newest quarter in the data must be the quarter in the file name, and both files must have the same
  staleness       calendar based, following the real publishing dates on the page's change history: the ministry has
                  published a quarter's figures on 18 to 24 September (April to June), 18 December (July to September,
                  once on 16 January), 19 to 30 March (October to December) and 19 to 27 June (January to March). A
                  quarter is due when the third month after it ends is over, plus 21 days (so April to June is due by
                  21 October). A newest quarter older than the latest quarter that is due fails the load, so a
                  late publisher fails the load and nothing is replaced
  duplicates      see above
  coverage        at least `MIN_AREAS_PS1` (PS1) and `MIN_AREAS_PS2` (PS2) distinct ONS local authority codes (E06 to E09)
                  with at least one count in every quarter. The real minimum was 292 (PS1, first four quarters) and 281
                  (PS2, first four quarters); 296 in the newest quarter in both

PS1 and PS2 do not cover Wales, and the figures say nothing about authorities that reorganised later; mapping to current
authorities happens in dbt.
"""

from __future__ import annotations

import calendar
import csv
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_minimum, check_periods
from loaders.sources import govuk, http

LANDING = "government/statistical-data-sets/live-tables-on-planning-application-statistics"
TITLE_PS1 = "District planning application statistics (PS1) - full dataset"
TITLE_PS2 = "District planning application statistics (PS2) - full dataset"
TABLE_PS1 = "planning_decisions"
TABLE_PS2 = "planning_decisions_by_type"

ENCODING = "cp1252"
MAX_TITLE_ROWS = 20
IDENTIFYING = ["Region", "LPANM", "LPACD", "Quarter"]
AUTHORITY_CODE = r"E0[6-9][0-9]{6}"
MIN_AREAS_PS1 = 288
MIN_AREAS_PS2 = 276
FIRST_QUARTER_PS1 = (1996, 2)
FIRST_QUARTER_PS2 = (1979, 2)
GRACE_DAYS = 21
MIN_TIE_ROWS = 285
TOTALS_FROM = (2000, 1)
MOJIBAKE = ("\u00c3", "\u00e2\u20ac", "\u00c2")  # UTF-8 text read as Windows-1252 shows up as these sequences
REQUIRED_PS1 = ("Applications at beginning of the quarter", "Applications received", "Applications decided",
                "Applications withdrawn", "Application decisions delegated", "PDR; Offices to residential granted",
                "PDR; Retail to residential granted", "PDR; Agricultural to residential granted", "Enforcement notices issued")
# Local authority codes allowed to carry two names (or a name two codes) within one quarter; none in the real files.
IDENTITY_EXCEPTIONS: set[str] = set()
REGIONS = {"East Midlands", "East of England", "London", "North East", "North West", "South East", "South West",
           "West Midlands", "Yorkshire and the Humber", "National Parks"}
TEXT_COLUMNS = {"region", "lpanm", "lpacd", "quarter", "area_level", "f_year"}

# The count headings of PS2: "Total decisions; <label> (all)" and "Total granted; <label> (all)". Published label to name.
DEVELOPMENT_TYPES = {
    # the publisher's sums of the types below
    "grand total": "grand_total",
    "major total": "major_total",
    "minor total": "minor_total",
    "(other) total": "other_total",
    # major development
    "major dwellings": "major_dwellings",
    "major offices R&D light industry": "major_offices_rd_light_industry",
    "major general industry storage warehousing": "major_general_industry_storage_warehousing",
    "major retail and services": "major_retail_and_services",
    "major traveller caravan pitches": "major_traveller_caravan_pitches",
    "major all other developments": "major_all_other_developments",
    "public service infrastructure developments": "public_service_infrastructure_developments",
    # minor development
    "minor dwellings": "minor_dwellings",
    "minor offices R&D light industry": "minor_offices_rd_light_industry",
    "minor general industry storage warehousing": "minor_general_industry_storage_warehousing",
    "minor retail and services": "minor_retail_and_services",
    "minor traveller caravan pitches": "minor_traveller_caravan_pitches",
    "minor all other developments": "minor_all_other_developments",
    # everything else
    "(other) change of use": "change_of_use",
    "(other) householder developments": "householder_developments",
    "(other) advertisements": "advertisements",
    "(other) listed building consents (to alter or extend)": "listed_building_consents_to_alter_or_extend",
    "(other) listed building consents (to demolish)": "listed_building_consents_to_demolish",
    "(other) relevant demolition in a conservation area": "relevant_demolition_in_a_conservation_area",
    "(other) certificates of lawful development": "certificates_of_lawful_development",
    "(other) notifications": "notifications",
    "(other) all others": "all_others",
    # reported from January to March 2020, also counted in the types above
    "major Technical Details Consent": "major_technical_details_consent",
    "minor Technical Details Consent": "minor_technical_details_consent",
    "minor Permission in Principle": "minor_permission_in_principle",
}
# Labels of "Total decisions; <label> (all)" columns that are sums of a major and a minor column and are not loaded.
COMBINED_LABELS = {
    "major & minor dwellings", "major & minor offices R&D light industry", "major & minor general industry storage warehousing",
    "major & minor retail and services", "major & minor traveller caravan pitches", "major & minor all other developments",
    "major & minor public service infrastructure developments", "major & minor total",
}
MEASURES = ("decisions", "granted")

# The specific types that add up to each total, checked on every row from TOTALS_FROM (see the docstring).
_MAJOR = ["major_dwellings", "major_offices_rd_light_industry", "major_general_industry_storage_warehousing",
          "major_retail_and_services", "major_traveller_caravan_pitches", "major_all_other_developments",
          "public_service_infrastructure_developments"]
TOTAL_PARTS = {
    "major_total": _MAJOR,
    "minor_total": [n.replace("major_", "minor_") for n in _MAJOR[:-1]],
    "other_total": ["change_of_use", "householder_developments", "advertisements", "listed_building_consents_to_alter_or_extend",
                    "listed_building_consents_to_demolish", "relevant_demolition_in_a_conservation_area",
                    "certificates_of_lawful_development", "notifications", "all_others"],
}

_COUNT_HEADING = re.compile(r"Total (decisions|granted); (.*)")
_COUNT_SHAPE = re.compile(r"(.+) \((all|excluding PAs|PAs only)\)")
_QUARTER = re.compile(r"([0-9]{4}) Q([1-4])")
_WHOLE = re.compile(r"-?[0-9]+")

# Decided one by one on 26 November 2026 by reading every code and name in both files (see the docstring).
LEVEL_CODES = {
    "local_authority": [
        "A1340", "B0610", "B3220", "C0820", "C1815", "E3905", "F1420", "F2225", "F2930", "F3925", "G0310", "G1305",
        "H02000001", "H02000003", "H02000004", "H02000005", "H02000006", "H02000008", "H02000010", "H02000012",
        "H02000028", "H02000029", "H02000030", "H02000034", "H02000040", "H02000041", "H02000042", "H02000043",
        "H02000044", "H02000045", "H02000085", "H02000086", "H02000087", "H02000129", "H02000130", "H02000133",
        "H02000148", "H02000149", "H02000151", "H02000152", "H02000153", "H02000155", "H02000156", "H02000157",
        "H02000162", "H02000165", "H02000216", "H02000217", "H02000221", "H02000243", "H02000244", "H02000245",
        "H02000246", "H02000247", "H02000248", "H02000294", "H02000296", "H02000297", "H02000309", "H02000313",
        "H02000323", "H02000330", "H02000338", "H02000363", "H02000372", "H02000373", "H02000375", "H02000387",
        "H02000389", "H02000396", "H02000398", "H02000399", "H1325", "J0215", "J3205", "J3910", "K0615", "K0805",
        "K3225", "L0635", "L0825", "L2305", "M1330", "N0220", "N1405", "N2915", "N3210", "P0620", "P0810", "P3230",
        "Q0830", "Q2908", "R2928", "T0633", "T2920", "T3915", "U1810", "V1315", "V1830", "V2913", "W1335", "X0605",
        "X3215", "X3920", "Y0815", "Y2240", "Z1320",
    ],
    "development_corporation": [
        "A9580", "F9525", "J9510", "K9530", "M9565", "M9570", "R9509", "T9515", "V9508", "W9575", "X9520", "Y9540",
        "Z9560",
    ],
    "other": [
        "733", "B2721", "B2911", "C4221", "C4323", "C4513", "D1116", "E1136", "E3321", "E4608", "F0921", "F4248",
        "F4716", "H3436", "J2706", "K4633", "L0737", "L1046", "L4328", "L4518", "N0906", "N2711", "P0926", "P1031",
        "P2731", "P4313", "Q0932", "Q4421", "Q4523", "Q5843", "R0729", "R1126", "U0741", "U0931", "U4638", "V2737",
        "V5903", "W1131", "X1151", "X2906", "X4623", "X5753", "Y0727", "Y1036", "Y2926", "Y4406", "Z0631", "Z4528",
    ],
}
LEVEL_NAMES_WITHOUT_CODE = {
    "local_authority": [
        "Beverley",
    ],
    "national_park": [
        "Broads Authority",
    ],
    "development_corporation": [
        "Birmingham Heartlands Development Corporation",
        "Black Country Development Corporation",
        "Central Manchester Development Corporation",
        "Leeds Urban",
        "London Docklands",
        "London Docklands Development Corporation",
        "Merseyside",
        "Merseyside Development Corporation",
        "Plymouth Development Corporation",
        "Sheffield Development Corporation",
        "Teeside Development Corporation",
        "Teesside",
        "Trafford Park",
        "Trafford Park Development Corporation",
        "Tyne and Wear",
        "Tyne and Wear Development Corporation",
    ],
    "other": [
        "Allerdale (within National Park boundaires)",
        "Alnwick (within National Park boundaires)",
        "Barnsley (within National Park boundaires)",
        "Berwick-upon-Tweed (within National Park boundaires)",
        "Birmingham excluding Development Corporation",
        "Birmingham pre Development Corporation",
        "Bristol pre Development Corporation",
        "Copeland (within National Park boundaires)",
        "Craven (within National Park boundaires)",
        "Derbyshire Dales (within National Park boundaires)",
        "Eden (within National Park boundaires)",
        "Hambleton (within National Park boundaires)",
        "Hartlepool excluding Development Corporation",
        "High Peak (within National Park boundaires)",
        "Kirklees (within National Park boundaires)",
        "Langbaurgh",
        "Langbaurgh on Tees pre Development Corporation",
        "Leeds pre Development Corporation",
        "Liverpool (excluding the Development Corporation)",
        "Liverpool pre Development Corporation",
        "Macclesfield (within National Park boundaires)",
        "Manchester pre Development Corporation",
        "Mid Devon (within National Park boundaires)",
        "Middlesbrough (excluding the Development Corporation)",
        "Middlesbrough pre Development Corporation",
        "Newcastle upon Tyne out Development Corporation",
        "Newcastle upon Tyne pre Development Corporation",
        "Newham (excluding the Development Corporation)",
        "Newham pre Development Corporation",
        "North Devon Exmoor National Park",
        "North East Derbyshire (within National Park boundaires)",
        "North Tyneside (excluding the Development Corporation)",
        "North Tyneside pre Development Corporation",
        "Oldham (within National Park boundaires)",
        "Plymouth pre Development Corporation",
        "Redcar and Cleveland (within National Park boundaires)",
        "Redcar and Cleveland and Development Corporation",
        "Richmondshire (within National Park boundaires)",
        "Ryedale (within National Park boundaires)",
        "Sandwell (excluding the Development Corporation)",
        "Sandwell pre Development Corporation",
        "Scarborough (within National Park boundaires)",
        "Sefton (excluding the Development Corporation)",
        "Sefton pre Development Corporation",
        "Sheffield (within National Park boundaires)",
        "Sheffield pre Development Corporation",
        "South Hams (within National Park boundaires)",
        "South Lakeland (within National Park boundaires)",
        "South Tyneside (excluding the Development Corporation)",
        "South Tyneside pre Development Corporation",
        "Southwark (excluding the Development Corporation)",
        "Southwark pre Development Corporation",
        "Staffs Moorlands (within National Park boundaires)",
        "Stockton-on-Tees (excluding the Development Corporation)",
        "Stockton-on-Tees pre Development Corporation",
        "Sunderland (excluding the Development Corporation)",
        "Sunderland pre Development Corporation",
        "Teignbridge (within National Park boundaires)",
        "Tower Hamlets (excluding the Development Corporation)",
        "Tower Hamlets pre Development Corporation",
        "Trafford (excluding the Development Corporation)",
        "Trafford pre Development Corporation",
        "Tynedale (within National Park boundaires)",
        "Walsall (excluding the Development Corporation)",
        "Walsall pre Development Corporation",
        "West Devon (within National Park boundaires)",
        "West Somerset (within National Park boundaries)",
        "Wirral (excluding the Development Corporation)",
        "Wirral pre Development Corporation",
        "Wolverhampton (excluding the Development Corporation)",
        "Wolverhampton pre Development Corporation",
    ],
}
LEVEL_BY_CODE = {code: level for level, codes in LEVEL_CODES.items() for code in codes}
LEVEL_BY_NAME = {name: level for level, names in LEVEL_NAMES_WITHOUT_CODE.items() for name in names}
assert sum(map(len, LEVEL_CODES.values())) == len(LEVEL_BY_CODE), "a code is in two levels"
assert sum(map(len, LEVEL_NAMES_WITHOUT_CODE.values())) == len(LEVEL_BY_NAME), "a name is in two levels"

_ONS_LEVELS = {"E06": "local_authority", "E07": "local_authority", "E08": "local_authority", "E09": "local_authority",
               "E10": "county", "E11": "county", "E26": "national_park", "E51": "development_corporation", "E92": "england"}

# Repeats the publisher's files really contain. Anything else that repeats stops the load.
IDENTICAL_REPEATS = {("E07000112", "Shepway")}  # PS1: each of 15 quarters listed twice, identical, second copy dropped
DIFFERENT_REPEATS = {("-", "Birmingham pre Development Corporation"),  # PS2: two rows with different numbers, both kept
                     ("-", "South Lakeland (within National Park boundaires)")}


# What the two rows of each known repeated pair are, as far as the publisher's names and the data show.
ROW_PARTS = {
    ("-", "Birmingham pre Development Corporation"):
        "two rows per quarter from 1979 Q2 to 1987 Q3 (34 quarters); the first row in the file has the larger grand total decisions "
        "in 32 of the 34 quarters, the second in 2; the publisher's name and dictionary do not say what the two parts are",
    ("-", "South Lakeland (within National Park boundaires)"):
        "the district's area inside two national parks, 1996 Q2 to 1999 Q4; from 2000 Q1 the publisher gives them the codes "
        "U0931 and Q0932, and the grand total decisions in part 1 are closest to U0931 and in part 2 to Q0932 (14 of 15 quarters; the first row is the larger in 14); which park is which "
        "is not stated",
}

# PS1 applications decided and PS2 grand total decisions agree in every quarter from 2014 Q2 on. Before that they differ,
# measured over the authorities that have a value in both files (PS2 minus PS1, with the code `-` rows left out). The
# keys are quarter numbers (year * 4 + quarter - 1) and a quarter must differ by exactly its recorded amount. The cause of
# the early differences has not been found.
TIE_OUT_EXCEPTIONS: dict[int, int] = {
    7985: -619,  # 1996 Q2
    7986: 583,  # 1996 Q3
    7987: -359,  # 1996 Q4
    7988: -223,  # 1997 Q1
    7989: -225,  # 1997 Q2
    7990: -225,  # 1997 Q3
    7991: -153,  # 1997 Q4
    7992: -179,  # 1998 Q1
    7993: -519,  # 1998 Q2
    7994: -508,  # 1998 Q3
    7995: -242,  # 1998 Q4
    7996: -469,  # 1999 Q1
    7997: 1612,  # 1999 Q2
    7998: 1250,  # 1999 Q3
    7999: -567,  # 1999 Q4
    8000: -111,  # 2000 Q1
    8001: 78,  # 2000 Q2
    8002: -5290,  # 2000 Q3
    8003: -96,  # 2000 Q4
    8004: -93,  # 2001 Q1
    8005: -338,  # 2001 Q2
    8006: -44,  # 2001 Q3
    8007: -217,  # 2001 Q4
    8008: 198,  # 2002 Q1
    8009: 8,  # 2002 Q2
    8010: -170,  # 2002 Q3
    8011: -145,  # 2002 Q4
    8012: -250,  # 2003 Q1
    8013: -110,  # 2003 Q2
    8014: 22,  # 2003 Q3
    8015: -475,  # 2003 Q4
    8016: 437,  # 2004 Q1
    8017: -54,  # 2004 Q2
    8018: -231,  # 2004 Q3
    8019: -66,  # 2004 Q4
    8020: -41,  # 2005 Q1
    8021: -24,  # 2005 Q2
    8022: -84,  # 2005 Q3
    8023: -12,  # 2005 Q4
    8024: 641,  # 2006 Q1
    8025: -81,  # 2006 Q2
    8026: -114,  # 2006 Q3
    8027: -68,  # 2006 Q4
    8028: -307,  # 2007 Q1
    8029: 301,  # 2007 Q2
    8030: 100,  # 2007 Q3
    8031: 765,  # 2007 Q4
    8032: 390,  # 2008 Q1
    8033: 234,  # 2008 Q2
    8034: 496,  # 2008 Q3
    8035: 201,  # 2008 Q4
    8036: 172,  # 2009 Q1
    8037: -405,  # 2009 Q2
    8038: -268,  # 2009 Q3
    8039: -416,  # 2009 Q4
    8040: -14,  # 2010 Q1
    8041: -17,  # 2010 Q2
    8042: -6,  # 2010 Q3
    8043: -13,  # 2010 Q4
    8044: -11,  # 2011 Q1
    8045: -15,  # 2011 Q2
    8046: -21,  # 2011 Q3
    8047: -17,  # 2011 Q4
    8048: -17,  # 2012 Q1
    8049: -13,  # 2012 Q2
    8050: -13,  # 2012 Q3
    8051: -18,  # 2012 Q4
    8052: -9,  # 2013 Q1
    8053: -9,  # 2013 Q2
    8054: -22,  # 2013 Q3
    8055: -17,  # 2013 Q4
    8056: 34,  # 2014 Q1
}


# Per quarter, the count of local authority codes with a value in only one of the two files (quarters not listed: none).
ONE_SIDED_AUTHORITIES: dict[int, int] = {
    7985: 92,  # 1996 Q2
    7986: 92,  # 1996 Q3
    7987: 92,  # 1996 Q4
    7988: 92,  # 1997 Q1
    7989: 86,  # 1997 Q2
    7990: 86,  # 1997 Q3
    7991: 86,  # 1997 Q4
    7992: 86,  # 1998 Q1
    7993: 70,  # 1998 Q2
    7994: 70,  # 1998 Q3
    7995: 70,  # 1998 Q4
    7996: 70,  # 1999 Q1
    7997: 70,  # 1999 Q2
    7998: 70,  # 1999 Q3
    7999: 70,  # 1999 Q4
    8037: 4,  # 2009 Q2
    8038: 2,  # 2009 Q3
    8039: 2,  # 2009 Q4
    8040: 11,  # 2010 Q1
    8041: 6,  # 2010 Q2
    8042: 3,  # 2010 Q3
    8043: 2,  # 2010 Q4
    8044: 2,  # 2011 Q1
    8045: 6,  # 2011 Q2
    8046: 5,  # 2011 Q3
    8047: 3,  # 2011 Q4
    8048: 4,  # 2012 Q1
    8049: 2,  # 2012 Q2
    8050: 2,  # 2012 Q3
}


@dataclass(frozen=True)
class Result:
    rows: int  # data rows written, not counting the header
    newest: tuple[int, int]  # (year, quarter) of the newest quarter
    dropped: int  # identical repeats left out
    columns: list[str]  # the output header
    areas: dict  # quarter label to the local authority level codes with a value, for the one-sided check
    decided: dict  # (code, name, quarter) to PS1 applications decided or PS2 grand total decisions, for the tie-out


def _today() -> date:
    return date.today()


# --- finding the files ---------------------------------------------------------------------------------------------------

def release_quarter(filename: str) -> tuple[int, int]:
    """(year, quarter number) of the quarter that ends in the `YYYYMM` of a file name like `PS1_..._202606_.csv`."""
    match = re.search(r"__([0-9]{4})([0-9]{2})_\.csv$", filename)
    if not match or int(match.group(2)) not in (3, 6, 9, 12):
        raise LookupError(f"{filename} names no quarter end (a YYYYMM ending in 03, 06, 09 or 12) before `_.csv`")
    return int(match.group(1)), int(match.group(2)) // 3


def _files() -> tuple[govuk.Attachment, govuk.Attachment]:
    items = govuk.attachments(LANDING)
    return govuk.find_attachment(items, title_startswith=TITLE_PS1), govuk.find_attachment(items, title_startswith=TITLE_PS2)


def _release(ps1: govuk.Attachment, ps2: govuk.Attachment) -> tuple[int, int]:
    first, second = release_quarter(ps1.filename), release_quarter(ps2.filename)
    if first != second:
        raise ValueError(f"PS1 is the {_show(_number(first))} release but PS2 is the {_show(_number(second))} release; "
                         f"the two files are from different releases")
    return first


def edition() -> str:
    ps1, ps2 = _files()
    year, quarter = _release(ps1, ps2)
    return f"{year}{quarter * 3:02d}"


# --- quarters and the calendar -------------------------------------------------------------------------------------------

def _number(quarter: tuple[int, int]) -> int:
    return quarter[0] * 4 + quarter[1] - 1


def _show(number: int) -> str:
    return f"{number // 4} Q{number % 4 + 1}"


def _due(number: int) -> date:
    """Last day by which the ministry should have published quarter `number`: the third month after it ends, plus a grace."""
    year, index = divmod(number, 4)
    month = (index + 1) * 3 + 3
    year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
    return date(year, month, calendar.monthrange(year, month)[1]) + timedelta(days=GRACE_DAYS)


def check_current(newest: tuple[int, int], today: date) -> None:
    """Raise if a quarter after `newest` was due before `today`; the message names both quarters."""
    number = _number(newest)
    expected = number
    while _due(expected + 1) < today:
        expected += 1
    if expected > number:
        raise ValueError(f"newest quarter {_show(number)} is out of date: {_show(expected)} was due by "
                         f"{_due(expected).isoformat()} and today is {today.isoformat()}; the ministry is late or the page is old")


# --- columns and area level ----------------------------------------------------------------------------------------------

def column_name(heading: str) -> str:
    """A heading as a lower case column name with underscores: `PDR; Offices to residential granted` -> `pdr_offices_to_residential_granted`."""
    text = heading.strip().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def area_level(code: str, name: str) -> str:
    """The area level of a row from its code (and, for the code `-`, its name); anything not decided raises."""
    if re.fullmatch(r"E[0-9]{8}", code):
        level = _ONS_LEVELS.get(code[:3])
        if level is None:
            raise ValueError(f"unknown ONS code {code!r} on {name!r}: the prefix {code[:3]} is not one this loader knows")
        return level
    if code == "-":
        if name in LEVEL_BY_NAME:
            return LEVEL_BY_NAME[name]
        raise ValueError(f"{name!r} has the code '-' and is not in LEVEL_NAMES_WITHOUT_CODE, so its area level is not decided")
    if code in LEVEL_BY_CODE:
        return LEVEL_BY_CODE[code]
    raise ValueError(f"unknown area code {code!r} on {name!r}: not an ONS code and not in LEVEL_CODES, so its area level is not decided")


def kept_headings() -> list[tuple[str, tuple[str, str]]]:
    """Every PS2 heading that is loaded, with its (development_type, measure), in output order."""
    return [(f"Total {measure}; {label} (all)", (name, measure))
            for label, name in DEVELOPMENT_TYPES.items() for measure in MEASURES]


def development_type_name(label: str) -> str:
    """The rule behind DEVELOPMENT_TYPES: drop a leading `(other) `, write `R&D` as `rd`, then lower case with underscores.

    The one exception is the label `(other) total`, which is `other_total` so it sits beside the other three totals.
    """
    return column_name(re.sub(r"^\(other\) ", "", label.replace("R&D", "RD")))


def measure_tie_out(ps1: dict, ps2: dict) -> dict[int, tuple[int, int]]:
    """Quarter number to (rows in common, PS2 minus PS1) over the (code, name, quarter) keys both files carry."""
    sums: dict[int, list[int]] = {}
    for key, value in ps1.items():
        if key in ps2:
            entry = sums.setdefault(_quarter_number(key[2]), [0, 0])
            entry[0] += 1
            entry[1] += ps2[key] - value
    return {quarter: (count, diff) for quarter, (count, diff) in sums.items()}


def check_tie_out(ps1: dict, ps2: dict, *, min_rows: int | None = None) -> None:
    """Per quarter, PS1 `applications decided` and PS2 `grand_total` decisions over the rows both files carry must differ by
    exactly the recorded amount: nothing for a quarter outside TIE_OUT_EXCEPTIONS, the recorded difference for one in it.

    Both arguments map (code, name, quarter label) to a count; blanks are not in them. Each quarter must have at least
    `min_rows` common rows. The message names the quarter and the measured difference (and the recorded one).
    """
    min_rows = MIN_TIE_ROWS if min_rows is None else min_rows
    for number, (count, diff) in sorted(measure_tie_out(ps1, ps2).items()):
        quarter = _show(number)
        if count < min_rows:
            raise ValueError(f"tie-out {quarter}: only {count} authorities have a value in both files, expected at least {min_rows}")
        if number not in TIE_OUT_EXCEPTIONS:
            if diff:
                raise ValueError(f"PS1 applications decided and PS2 grand total decisions differ by {diff} in {quarter} "
                                 f"(PS2 minus PS1, {count} authorities) and the quarter is not in TIE_OUT_EXCEPTIONS")
        elif diff != TIE_OUT_EXCEPTIONS[number]:
            raise ValueError(f"tie-out {quarter}: PS2 minus PS1 is recorded as {TIE_OUT_EXCEPTIONS[number]} in TIE_OUT_EXCEPTIONS "
                             f"but measured {diff} ({count} authorities); the publisher changed old figures or a file is wrong")


def measure_one_sided(areas1: dict, areas2: dict) -> dict[int, int]:
    """Quarter number to the count of local authority codes with a value in only one of the two files (zero counts left out)."""
    found = {}
    for quarter in areas1.keys() & areas2.keys():
        count = len(areas1[quarter] ^ areas2[quarter])
        if count:
            found[_quarter_number(quarter)] = count
    return found


def check_one_sided(areas1: dict, areas2: dict) -> None:
    """Per quarter, the number of local authority codes that have a value in one file but not the other must be the count
    recorded in ONE_SIDED_AUTHORITIES (none for a quarter outside it). A block of authorities missing from one file moves
    this count; the sums alone would hide it, because the tie-out only compares rows both files have.

    Both arguments map a quarter label to the set of local authority level codes (not `-`) with a value in that file.
    """
    measured = measure_one_sided(areas1, areas2)
    for quarter in sorted(areas1.keys() & areas2.keys(), key=_quarter_number):
        number = _quarter_number(quarter)
        count, recorded = measured.get(number, 0), ONE_SIDED_AUTHORITIES.get(number, 0)
        if count != recorded:
            raise ValueError(f"{quarter}: {count} local authority codes have a value in only one file (PS1 applications decided "
                             f"or PS2 grand total decisions), recorded {recorded} in ONE_SIDED_AUTHORITIES")


def _check_totals(values: dict, *, where: str, quarter: int, totals_from: tuple[int, int] = TOTALS_FROM) -> None:
    """The publisher's totals against their parts, for one row: the grand total always, major, minor and other from TOTALS_FROM."""
    for measure in MEASURES:
        grand = [values[(name, measure)] for name in ("grand_total", "major_total", "minor_total", "other_total")]
        if None not in grand and grand[0] != sum(grand[1:]):
            raise ValueError(f"PS2: grand_total {measure} for {where} is {grand[0]}, not the sum of major_total, minor_total and "
                             f"other_total ({sum(grand[1:])})")
        if quarter < _number(totals_from):
            continue
        for total, parts in TOTAL_PARTS.items():
            present = [values[(p, measure)] for p in parts if values[(p, measure)] is not None]
            if values[(total, measure)] in (None, 0):
                continue  # a blank or zero total over blank types is how the publisher writes "nothing here"
            if not present:
                raise ValueError(f"PS2: {total} {measure} for {where} is {values[(total, measure)]} but every development type is blank")
            if values[(total, measure)] != sum(present):
                raise ValueError(f"PS2: {total} {measure} for {where} is {values[(total, measure)]}, not the sum of its "
                                 f"development types ({sum(present)})")


def ps1_schema(columns: list[str]) -> Schema:
    return [(name, "STRING" if name in TEXT_COLUMNS else "INT64") for name in columns]


PS2_SCHEMA: Schema = [("region", "STRING"), ("lpanm", "STRING"), ("lpacd", "STRING"), ("quarter", "STRING"),
                      ("area_level", "STRING"), ("row_part", "INT64"), ("development_type", "STRING"), ("measure", "STRING"), ("value", "INT64")]


# --- reading -------------------------------------------------------------------------------------------------------------

def _check_no_bom(path: Path, kind: str) -> None:
    with Path(path).open("rb") as handle:
        if handle.read(3) == b"\xef\xbb\xbf":
            raise ValueError(f"{kind}: the file starts with a UTF-8 byte order mark, so it is not the Windows-1252 file the "
                             f"publisher sends; the loader rejects it rather than guess")


def _open(handle, kind: str):
    """Skip the title rows, check the first four headings and return (header, reader)."""
    reader = csv.reader(handle)
    header = None
    for row in reader:
        if row and row[0].strip() == "Region":
            header = [cell.strip() for cell in row]
            break
        if reader.line_num >= MAX_TITLE_ROWS:
            break
    if header is None:
        raise ValueError(f"{kind}: no header row (a first cell of Region) in the first {MAX_TITLE_ROWS} lines")
    for position, expected in enumerate(IDENTIFYING):
        found = header[position] if position < len(header) else None
        if found != expected:
            raise ValueError(f"{kind}: column {position + 1} should be {expected}, found {found}")
    return header, reader


def _rows(reader, header: list[str], kind: str):
    """Yield (line, row) for each data row after checking its width, region and quarter."""
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"{kind}: line {reader.line_num} has {len(row)} cells, the header has {len(header)}")
        for cell in row[:3]:
            if any(marker in cell for marker in MOJIBAKE):
                raise ValueError(f"{kind}: line {reader.line_num}: {cell!r} is mojibake (UTF-8 text read as Windows-1252); "
                                 f"the file is not Windows-1252")
        if row[0] not in REGIONS:
            raise ValueError(f"{kind}: line {reader.line_num}: region {row[0]!r} is not one of the known regions")
        if not _QUARTER.fullmatch(row[3]):
            raise ValueError(f"{kind}: line {reader.line_num}: quarter {row[3]!r} is not like 1996 Q2")
        yield reader.line_num, row


def _count(cell: str, *, kind: str, line: int, heading: str) -> str:
    """A count cell: `..` or blank become empty, a whole number stays, anything else raises."""
    if cell in ("..", ""):
        return ""
    if not _WHOLE.fullmatch(cell):
        raise ValueError(f"{kind}: line {line}: {heading!r} value {cell!r} is not a whole number, `..` or empty")
    return cell


def _quarter_number(label: str) -> int:
    match = _QUARTER.fullmatch(label)
    return int(match.group(1)) * 4 + int(match.group(2)) - 1


class _Keys:
    """The natural key (code, name, quarter), with the repeats the real files contain handled and no others."""

    def __init__(self, kind: str, identical: set, different: set):
        self.kind, self.identical, self.different = kind, identical, different
        self.seen: dict[tuple, list] = {}
        self.dropped = 0

    def admit(self, key: tuple, values: tuple) -> int:
        """The part number to write the row under (1, or 2 for the second row of a known pair), or 0 for a dropped repeat."""
        earlier = self.seen.setdefault(key, [])
        if not earlier:
            earlier.append(values)
            return 1
        who = key[:2]
        if who in self.identical and len(earlier) == 1 and earlier[0] == values:
            self.dropped += 1
            return 0
        if who in self.different and len(earlier) == 1:
            if earlier[0] == values:
                raise ValueError(f"{self.kind}: two identical rows for {key}: a true duplicate, not two parts")
            earlier.append(values)
            return 2
        raise ValueError(f"{self.kind}: repeated key (code, name, quarter): {key}")


class _Coverage:
    """Distinct ONS local authority codes that carry at least one count, by quarter, and the quarters seen."""

    def __init__(self, kind: str):
        self.kind, self.areas, self.quarters = kind, {}, set()
        self.names: dict[tuple, set] = {}  # (quarter, code) to names, local authorities only
        self.codes: dict[tuple, set] = {}  # (quarter, name) to codes, local authorities only

    def add(self, row: list[str], has_value: bool, level: str = "") -> None:
        if level == "local_authority" and row[2] != "-":
            self.names.setdefault((row[3], row[2]), set()).add(row[1])
            self.codes.setdefault((row[3], row[1]), set()).add(row[2])
        self.quarters.add(_quarter_number(row[3]))
        codes = self.areas.setdefault(row[3], set())
        if has_value:
            codes.add(row[2])

    def check(self, *, release: tuple[int, int], first: tuple[int, int], min_areas: int) -> tuple[int, int]:
        if not self.quarters:
            raise ValueError(f"{self.kind} holds no data rows")
        for (quarter, code), names in sorted(self.names.items(), key=lambda item: (_quarter_number(item[0][0]), item[0][1])):
            if len(names) > 1 and code not in IDENTITY_EXCEPTIONS:
                raise ValueError(f"{self.kind} {quarter}: local authority code {code} carries two names {sorted(names)}; "
                                 f"add the code to IDENTITY_EXCEPTIONS if that is a documented rename")
        for (quarter, name), codes in sorted(self.codes.items(), key=lambda item: (_quarter_number(item[0][0]), item[0][1])):
            if len(codes) > 1 and not codes & IDENTITY_EXCEPTIONS:
                raise ValueError(f"{self.kind} {quarter}: local authority name {name!r} is under two codes {sorted(codes)}; "
                                 f"add a code to IDENTITY_EXCEPTIONS if that is a documented rename")
        check_periods(sorted(self.quarters), noun="quarter", show=_show, first=_number(first))
        newest = max(self.quarters)
        if newest != _number(release):
            raise ValueError(f"{self.kind}: newest quarter in the data is {_show(newest)}, but the release is for "
                             f"{_show(_number(release))}")
        for quarter in sorted(self.areas, key=_quarter_number):
            check_minimum(self.areas[quarter], AUTHORITY_CODE, minimum=min_areas, where=f"{self.kind} {quarter}",
                          what="local authority value")
        return newest // 4, newest % 4 + 1


def convert_ps1(source: Path, target: Path, *, release: tuple[int, int], min_areas: int = MIN_AREAS_PS1,
                first: tuple[int, int] = FIRST_QUARTER_PS1) -> Result:
    """Read PS1, check it and write it as UTF-8 CSV with a header: every column, plus `area_level` after `quarter`."""
    kind = "PS1"
    _check_no_bom(source, kind)
    with Path(source).open(newline="", encoding=ENCODING) as handle, Path(target).open("w", newline="", encoding="utf-8") as out:
        header, reader = _open(handle, kind)
        if header[-1] != "F_Year":
            raise ValueError(f"{kind}: last column should be F_Year, found {header[-1]}")
        for required in REQUIRED_PS1:
            if required not in header:
                raise ValueError(f"{kind}: column {required!r} is missing from the file")
        names = [column_name(h) for h in header]
        for name, n in Counter(names).items():
            if n > 1:
                raise ValueError(f"{kind}: {n} headings give the same column name {name!r}")
        columns = names[:4] + ["area_level"] + names[4:]
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(columns)
        keys, coverage, written, decided, areas = _Keys(kind, IDENTICAL_REPEATS, set()), _Coverage(kind), 0, {}, {}
        decided_at = header.index("Applications decided") - 4
        for line, row in _rows(reader, header, kind):
            counts = [_count(cell, kind=kind, line=line, heading=h) for cell, h in zip(row[4:-1], header[4:-1])]
            level = area_level(row[2], row[1])
            values = (*row[:4], level, *counts, row[-1])
            if not keys.admit((row[2], row[1], row[3]), values):
                continue
            coverage.add(row, any(counts), level)
            if row[2] != "-" and counts[decided_at] != "":
                decided[(row[2], row[1], row[3])] = int(counts[decided_at])
                if level == "local_authority":
                    areas.setdefault(row[3], set()).add(row[2])
            writer.writerow(values)
            written += 1
        newest = coverage.check(release=release, first=first, min_areas=min_areas)
    return Result(written, newest, keys.dropped, columns, areas, decided)


def _ps2_columns(header: list[str]) -> list[tuple[int, tuple[str, str]]]:
    """Positions and (development_type, measure) of the kept PS2 columns; raises for headings with no mapping."""
    for heading in header:
        match = _COUNT_HEADING.fullmatch(heading)
        if not match:
            continue
        shape = _COUNT_SHAPE.fullmatch(match.group(2))
        if not shape:
            raise ValueError(f"PS2: heading {heading!r} starts like a decisions or granted count but has a shape this loader "
                             f"does not know (expected (all), (excluding PAs) or (PAs only))")
        label = shape.group(1)
        if label not in DEVELOPMENT_TYPES and label not in COMBINED_LABELS:
            raise ValueError(f"PS2: heading {heading!r}: no mapping for development type {label!r}; add it to "
                             f"DEVELOPMENT_TYPES (to load it) or COMBINED_LABELS (to leave it out)")
    counts = Counter(header)
    found = []
    for heading, pair in kept_headings():
        if counts[heading] != 1:
            raise ValueError(f"PS2: column {heading!r} is missing from the file" if not counts[heading]
                             else f"PS2: column {heading!r} appears {counts[heading]} times")
        found.append((header.index(heading), pair))
    return found


def convert_ps2(source: Path, target: Path, *, release: tuple[int, int], min_areas: int = MIN_AREAS_PS2,
                first: tuple[int, int] = FIRST_QUARTER_PS2, totals_from: tuple[int, int] = TOTALS_FROM) -> Result:
    """Read PS2, check it and write the kept columns as UTF-8 long CSV with a header."""
    kind = "PS2"
    _check_no_bom(source, kind)
    columns = [name for name, _ in PS2_SCHEMA]
    with Path(source).open(newline="", encoding=ENCODING) as handle, Path(target).open("w", newline="", encoding="utf-8") as out:
        header, reader = _open(handle, kind)
        kept = _ps2_columns(header)
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(columns)
        keys, coverage, written, decided, areas = _Keys(kind, set(), DIFFERENT_REPEATS), _Coverage(kind), 0, {}, {}
        for line, row in _rows(reader, header, kind):
            counts = [_count(row[i], kind=kind, line=line, heading=header[i]) for i, _ in kept]
            level = area_level(row[2], row[1])
            part = keys.admit((row[2], row[1], row[3]), tuple(counts))
            if not part:
                continue
            values = {pair: (int(count) if count != "" else None) for (_, pair), count in zip(kept, counts)}
            _check_totals(values, where=f"{row[1]} ({row[2]}) in {row[3]} (line {line})", quarter=_quarter_number(row[3]), totals_from=totals_from)
            coverage.add(row, any(counts), level)
            if row[2] != "-" and values[("grand_total", "decisions")] is not None:
                decided[(row[2], row[1], row[3])] = values[("grand_total", "decisions")]
                if level == "local_authority":
                    areas.setdefault(row[3], set()).add(row[2])
            for (_, (development_type, measure)), value in zip(kept, counts):
                writer.writerow([*row[:4], level, part, development_type, measure, value])
                written += 1
        newest = coverage.check(release=release, first=first, min_areas=min_areas)
    return Result(written, newest, keys.dropped, columns, areas, decided)


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    ps1, ps2 = _files()
    release = _release(ps1, ps2)
    check_current(release, _today())
    file1 = http.download(ps1.url, workdir / "ps1.csv", headers=http.BROWSER_HEADERS)
    file2 = http.download(ps2.url, workdir / "ps2.csv", headers=http.BROWSER_HEADERS)

    # Both files are read and checked before either table is replaced.
    out1, out2 = workdir / f"{TABLE_PS1}.csv", workdir / f"{TABLE_PS2}.csv"
    result1 = convert_ps1(file1, out1, release=release, min_areas=MIN_AREAS_PS1, first=FIRST_QUARTER_PS1)
    result2 = convert_ps2(file2, out2, release=release, min_areas=MIN_AREAS_PS2, first=FIRST_QUARTER_PS2)
    check_tie_out(result1.decided, result2.decided)
    check_one_sided(result1.areas, result2.areas)
    return {
        TABLE_PS1: replace_table(client, TABLE_PS1, out1, ps1_schema(result1.columns), skip_leading_rows=1),
        TABLE_PS2: replace_table(client, TABLE_PS2, out2, PS2_SCHEMA, skip_leading_rows=1),
    }
