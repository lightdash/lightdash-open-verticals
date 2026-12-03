# Semantic layer — 23 models

Every model in this project is listed below, most-queried first. Read
only the model files you need — never the whole directory. To locate a
field whose model you do not know, Grep this directory for its name.
Mind the YAML shape: dimensions are `- name:` list entries under
`columns:`, but metrics are mapping keys under `meta.metrics:` — a
grep for `- name:` enumerates only dimensions, never metrics.
A `filters=` marker means the model declares model-level filters
(required/default/sql_filter) that affect every query against it —
read that model file before querying it.
A `urls=N` marker means N of the model's fields declare `urls:` —
link patterns whose values MUST render as links: `${value.raw}` is
the cell's raw value; `${row.<model>.<field>.raw}` references
another field in the same row (include that field in the query).
Check the marked model file before displaying any of its fields,
including fields queried through a join.

name  file  dims/metrics  joins  [filters]  [urls]  description
fct_sales  fct_sales.yml  dims=41 metrics=12  joins=dim_local_authority  Every home sale in England and Wales since 1995, one row per sale, from HM Land Registry Price Paid Data.
data_sources  data_sources.yml  dims=13 metrics=1  joins=-  Where each table comes from, its licence and attribution, and when it was last loaded.
fct_affordability  fct_affordability.yml  dims=15 metrics=7  joins=dim_local_authority  ONS house price to workplace earnings ratios by area, 1997 to 2025: median and lower quartile house prices, the earnings
fct_interest_rates  fct_interest_rates.yml  dims=8 metrics=5  joins=-  Bank of England rates for the whole UK, one row per month from January 1975: Bank Rate at the end of the month and the B
fct_rents  fct_rents.yml  dims=47 metrics=12  joins=dim_local_authority  ONS private rents by area and month from January 2015, as published: the average monthly rent and the rent index, overal
fct_council_tax_levels  fct_council_tax_levels.yml  dims=15 metrics=3  joins=dim_local_authority  Council tax bills set in England by financial year (April to March), 1993-94 to 2026-27: the average Band D bill and the
fct_rent_quartiles  fct_rent_quartiles.yml  dims=34 metrics=10  joins=dim_local_authority  ONS lower quartile, median and upper quartile monthly private rents by local authority and month, overall and by bedroom
dim_local_authority  dim_local_authority.yml  dims=5 metrics=0  joins=-  The 318 local authorities in England and Wales on current boundaries, with region and country.
fct_house_price_index  fct_house_price_index.yml  dims=59 metrics=18  joins=-  The official UK House Price Index by area and month, from HM Land Registry and ONS. Covers the whole UK; local figures s
agg_local_authority_monthly  agg_local_authority_monthly.yml  dims=19 metrics=16  joins=dim_local_authority  One row per local authority and month. Every registered sale counted from the sale file, with the official index beside 
dim_date  dim_date.yml  dims=22 metrics=0  joins=-  One row per day since 1995 with month, quarter, financial year and the year ending September that ONS uses for affordabi
dim_postcode  dim_postcode.yml  dims=23 metrics=1  joins=-  Every England and Wales postcode, live or terminated, with the areas it belongs to and its centre point.
fct_bank_rate_daily  fct_bank_rate_daily.yml  dims=7 metrics=3  joins=-  Bank of England Bank Rate on every working day it was published, from 2 January 1975, in percent. UK-wide.
fct_council_tax_stock  fct_council_tax_stock.yml  dims=10 metrics=3  joins=dim_local_authority  Valuation Office count of dwellings on the council tax list at 31 March 2026, by council tax band, for every level of ar
fct_dwellings_by_build_period  fct_dwellings_by_build_period.yml  dims=11 metrics=2  joins=dim_local_authority  Valuation Office count of dwellings at 31 March 2026 by council tax band and the period the dwelling was built, for ever
fct_dwellings_by_property_type  fct_dwellings_by_property_type.yml  dims=12 metrics=2  joins=dim_local_authority  Valuation Office count of dwellings at 31 March 2026 by council tax band, property type and number of bedrooms, for ever
fct_earnings  fct_earnings.yml  dims=11 metrics=3  joins=dim_local_authority  ONS Annual Survey of Hours and Earnings: median and lower quartile gross annual pay of the people who live in each area 
fct_house_building  fct_house_building.yml  dims=15 metrics=8  joins=dim_local_authority  Dwellings started and completed in England by local authority, from building control returns: by financial year from 198
fct_housing_supply  fct_housing_supply.yml  dims=33 metrics=9  joins=dim_local_authority  Net additional dwellings in England by local authority and financial year (April to March), from 2001-02, the government
fct_planning_applications  fct_planning_applications.yml  dims=96 metrics=6  joins=dim_local_authority  Planning applications handled by district planning authorities in England, by calendar quarter from 1996: applications r
fct_planning_by_development_type  fct_planning_by_development_type.yml  dims=13 metrics=9  joins=dim_local_authority  Planning decisions in England by development type and calendar quarter from 1979, with the number decided and the number
fct_possessions  fct_possessions.yml  dims=10 metrics=5  joins=dim_local_authority  Ministry of Justice possession actions in county courts, England and Wales, by local authority and quarter from 2003: cl
fct_repossession_sales  fct_repossession_sales.yml  dims=7 metrics=2  joins=-  HM Land Registry repossession sales by month from May 2016, for the nine English regions, England and Wales. There are n
