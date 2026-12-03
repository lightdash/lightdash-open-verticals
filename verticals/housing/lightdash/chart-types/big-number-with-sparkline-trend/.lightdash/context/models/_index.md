# Semantic layer — 7 models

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
fct_house_price_index  fct_house_price_index.yml  dims=25 metrics=16  joins=-  The official UK House Price Index by area and month, from HM Land Registry and ONS. Covers the whole UK; local figures s
dim_local_authority  dim_local_authority.yml  dims=5 metrics=0  joins=-  The 318 local authorities in England and Wales on current boundaries, with region and country.
agg_local_authority_monthly  agg_local_authority_monthly.yml  dims=11 metrics=8  joins=dim_local_authority  One row per local authority and month. Every registered sale counted from the sale file, with the official index beside 
dim_date  dim_date.yml  dims=22 metrics=0  joins=-  One row per day since 1995 with month, quarter, financial year and the year ending September that ONS uses for affordabi
dim_postcode  dim_postcode.yml  dims=23 metrics=1  joins=-  Every England and Wales postcode, live or terminated, with the areas it belongs to and its centre point.
