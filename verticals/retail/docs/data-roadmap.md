# Data roadmap: open data to join into UK retail at Christmas

Written 3 December 2026. Licences and links were checked on that day.

## What the project has now

| Source | Grain | Joins on |
|---|---|---|
| ONS Retail Sales Index and pounds data | Month (ONS reporting period) by kind of shop, since 1986 | `sector`, `month_start` |
| ONS UK spending on Revolut debit cards | Day by spending category and age, since 2020 | day |
| UCI Online Retail II | One gift retailer's invoice lines, 2009 to 2011 | kept apart on purpose: old and one business |
| Insolvency Service company insolvencies (PR #6) | Month by kind of insolvency and industry code, since 2016 | `retail_sector` and `month` to ONS retail sales |
| CDRC retail centres (fixed snapshot: 2021 boundaries, 2022 indicators) | One row per UK retail centre | kind of place and region to ONS footfall, through `dim_footfall_places`; output areas through `bridge_retail_centre_output_areas` |

## Added just before this (PR #5, What moves Christmas shopping)

These four landed in `weather-prices-footfall` while this roadmap was being written. They are not repeated below.

| Source | Licence | Joins on |
|---|---|---|
| ONS UK retail footfall (BT Active Intelligence), weekly | OGL v3.0 | week, to Revolut days and ONS months |
| ONS consumer price inflation (CPI) | OGL v3.0 | month, to deflate ONS sales into real terms |
| Open-Meteo historical weather (ERA5) | CC BY 4.0 | day, to Revolut spending and footfall |
| GOV.UK bank holidays | OGL v3.0 | day |

## Added in this PR

**Insolvency Service, company insolvency statistics, record-level data.** Monthly, OGL v3.0, every insolvent company in England, Wales and Scotland since January 2016 with its four- and five-digit industry code. The loader counts the records and stores no company names. A seed maps each retail industry class (47xx) to the ONS retail sales sector that covers it, and `fct_retail_sales` joins `fct_company_insolvencies` one-to-many on sector and month, with a composite primary key so Lightdash keeps sales from being counted twice. The new dashboard, When shops go bust, answers "do shops go bust after Christmas?" (no: December to February are the quietest months and March the busiest) and sets insolvencies against sales by kind of shop. England and Wales totals for 2016 match the published Table 1c (957).

## Added: CDRC retail centres (decided 3 December 2026)

**Consumer Data Research Centre, retail centre boundaries, typology and open indicators.** Josh decided to add it on 3 December 2026. The licence is the Open Government Licence v3.0, confirmed on https://data.geods.ac.uk/dataset/retail-centre-boundaries-and-open-indicators. The files sit behind a free GeoDS login, so Josh downloaded them once. `scripts/derive_cdrc_retail_centres.py` reduced them to the small CSV files in `data/cdrc/`: each centre's attributes and a point inside its boundary, the 2022 typology and indicators, the hierarchy and the output area lookup. The 70 MB GeoPackages are not kept. The snapshot does not change, so the loader has a fixed edition.

`dim_retail_centres` (6,423 centres) joins the weekly ONS footfall through a new hub, `dim_footfall_places`, on kind of place (town and city centres, local centres, retail parks) and on region. `bridge_retail_centre_output_areas` keeps the output area link for a later join to the housing project's neighbourhoods. The new dashboard is Britain's high streets.

Two findings:
- The centres most at risk from online shopping are in the better-off places.
- Retail parks, which CDRC rates least exposed to online shopping, are losing visitors fastest.

The required acknowledgement is on every chart and on About the data.

## Candidates

| Source | Publisher, link | Licence | Cadence | Join key | The story it adds | Verdict |
|---|---|---|---|---|---|---|
| UK Business Counts (enterprises by industry class) | ONS via Nomis, https://www.nomisweb.co.uk/datasets/idbrent | OGL v3.0 | Yearly (March) | industry class 47xx and year, to insolvencies | An insolvency rate per 1,000 shops of each kind, which fixes the "many small firms" caveat on the per £1bn chart | **Do next.** Obvious, open, same industry codes as the insolvency data |
| Workforce jobs by industry (JOBS02) | ONS, https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/employmentandemployeetypes/datasets/workforcejobsbyindustryjobs02 | OGL v3.0 | Quarterly, next 15 December 2026 | quarter, to ONS sales | How many people work in retail, and sales per job; the Christmas temp-hiring bump is visible in Q4 | **Do.** Only at industry section level (G, wholesale and retail together) in the main table, so say that plainly |
| Business demography, quarterly | ONS, https://www.ons.gov.uk/businessindustryandtrade/business/activitysizeandlocation/datasets/businessdemographyquarterlyexperimentalstatisticsuk | OGL v3.0 | Quarterly, latest 29 October 2026 | quarter and industry section, to insolvencies | Business births against closures, so insolvencies sit next to the new shops that open | **Do, after Business Counts.** Experimental statistics and section level only (G), so it cannot be split by kind of shop |
| Bank of England consumer credit (net lending, credit cards outstanding) | Bank of England Database, credit cards and all consumer credit excluding student loans | Open Government Licence v3.0: the Bank's legal page says "Reproduction of data in the Database is subject to the terms of the UK Open Government Licence" (https://www.bankofengland.co.uk/legal) | Monthly | month, to ONS sales and prices | Do people borrow to pay for Christmas? Credit card borrowing jumps every November | **Done 2026-12-03.** Resolved under Josh's rule for restricted sources; on checking, the Database itself is OGL (the permission wording is the Bank's general website terms), so no exception was needed. Loaded as `boe_consumer_credit`, joined on the month |
| ONS household final consumption by purpose (COICOP) | ONS quarterly national accounts | OGL v3.0 | Quarterly | quarter | Retail as a share of everything households spend | Later. Useful context, weak Christmas angle |
| ONS UK spending on credit and debit cards (CHAPS) | ONS | OGL v3.0 | Stopped: last release 16 May 2024 | day | Was the daily card spending series | **Skip.** Discontinued; the Revolut series already covers it |
| ONS online job adverts (Adzuna) | ONS | OGL v3.0 | Stopped: last release 24 October 2024 | week | Christmas temp-job adverts | **Skip.** Discontinued |
| BRC-KPMG retail sales monitor, BRC footfall | British Retail Consortium | Paid, members only | Monthly | month | Industry's own sales measure | **Skip.** Not open data |
| GfK consumer confidence | NIQ/GfK | Not open (press figures only) | Monthly | month | Mood before Christmas | **Skip.** Not open. The European Commission's consumer confidence survey for the UK stopped after Brexit |
| HMRC VAT registrations by industry | HMRC | OGL v3.0 | Discontinued | year | Business births | **Skip.** Replaced by ONS business demography above |
| Companies House live register by SIC | Companies House bulk data | OGL v3.0 | Monthly | industry class | Count of active retail companies | Possible alternative to UK Business Counts, but a 2 GB file for one number per class; Business Counts is simpler |

## Content ideas once the next sources land

- Insolvency rate per 1,000 shops by kind of shop (Business Counts joined to insolvencies on industry class and year).
- A "real terms" version of every sales chart, now that CPI is joined to `fct_retail_sales` through `dim_months`: are we buying more at Christmas, or paying more?
- Footfall against Revolut card spending on the same days, to show the move from the high street to online in the week before Christmas.
- Insolvencies against price rises by kind of shop (CPI through `dim_months`, insolvencies through the sector join), both now on the Retail sales explore.
