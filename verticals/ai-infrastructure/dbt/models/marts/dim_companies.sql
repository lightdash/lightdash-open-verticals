-- One row per company whose SEC filings are loaded. Joins company quarters, the AI clusters, chips and data centres each company owns
-- in the semantic layer.
select
    ticker,
    company,
    kind,
    sort_order as company_order,
    epoch_owner,
    epoch_short_name
from {{ ref('companies') }}
