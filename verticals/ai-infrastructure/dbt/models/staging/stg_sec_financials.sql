-- One row per figure as filed. The same period appears in several filings and cash flow figures are year to date;
-- fct_company_quarters picks one figure per period and works out each quarter.
select
    ticker,
    company,
    measure,
    tag,
    tag_rank,
    period_start,
    period_end,
    date_diff(period_end, period_start, day) as period_days,
    value_usd,
    form,
    filed,
    accession
from {{ source('raw', 'sec_financials') }}
