# Plan

**Story.** How big US consulting is, what it charges and pays, and who buys it: the market (revenue, jobs, pay, prices for four consulting industries), the federal government as a buyer (contract spending by industry, agency and firm), and the listed consultancies (revenue each quarter, and how much of it federal consulting contracts account for).

## Industries

Four NAICS industries, the spine every source joins on: 5412 accounting, tax and payroll; 5413 architecture and engineering; 5415 computer systems design (IT consulting); 5416 management, scientific and technical consulting. Seed `industries`.

## Sources

| id | Publisher | URL | Licence | Cadence | Newest seen | Grain | Joins on |
|---|---|---|---|---|---|---|---|
| bls_industry | US Bureau of Labor Statistics | api.bls.gov v1 | Public domain | monthly | Oct 2026 | series × month (jobs, average hourly pay, producer price index) | month, NAICS |
| census_qss | US Census Bureau, Quarterly Services Survey | census.gov/econ_getzippedfile/?programCode=QSS | Public domain | quarterly | Q3 2026 | NAICS × quarter × measure (revenue, expenses, revenue from businesses, governments, households) × adjusted | quarter, NAICS |
| usaspending | US Treasury, USAspending.gov | api.usaspending.gov v2 | Public domain | daily | Nov 2026 | NAICS × month obligations; NAICS × fiscal year × recipient (top 100); NAICS × fiscal year × agency | month / fiscal year, NAICS, firm |
| sec_consultancies | US SEC, EDGAR company facts | data.sec.gov/api/xbrl/companyfacts | Public records | quarterly | Q3 2026 | figure as filed (revenue, operating income) | quarter, ticker, firm |

## Joins

`dim_quarters` (hub) → `fct_industry_quarters` (QSS + BLS + federal obligations, one row per industry and quarter) and `fct_firm_quarters` (SEC). `dim_industries` → industry facts. `dim_firms` → `fct_firm_quarters` and `fct_federal_recipients` (seed `firms` maps USAspending recipient names to listed firms). `fct_firm_years` joins each firm's revenue to its federal consulting obligations by federal fiscal year.

## Dashboards

1. The consulting market: how big, how fast it grows, who pays (businesses, governments, households), jobs, pay and prices.
2. Consulting for the US government: federal consulting spend by month, industry, agency and firm.
3. The listed consultancies: revenue and margin by firm, and the share matched by federal consulting contracts.
4. About the data.
