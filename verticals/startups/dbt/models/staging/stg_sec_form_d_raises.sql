-- One row per Form D filing by an operating company (funds are dropped by the loader), with its primary issuer.
-- Amendments (D/A) are kept here; fct_form_d_raises folds them into the raise they amend.
with issuers as (
    select * from {{ source('raw', 'sec_form_d_issuers') }}
    where is_primary_issuer = 'YES'
)

select
    o.accession_number as filing_id,
    o.quarter,
    -- Filing dates are "2019-03-20 16:13:38" up to 2020 and "19-MAR-2021" after.
    coalesce(
        safe.parse_date('%d-%b-%Y', o.filing_date),
        date(safe.parse_timestamp('%Y-%m-%d %H:%M:%S', o.filing_date))
    ) as filed_on,
    o.form_type = 'D/A' or o.is_amendment = 'true' as is_amendment,
    i.cik,
    i.entity_name as issuer,
    -- Legal endings ("Inc.", "LLC", "Corp") come off before the shared name normaliser, so "Acme, Inc." and
    -- "Acme Corp" both match a YC company called Acme.
    {{ normalise_name("regexp_replace(lower(i.entity_name), r'[,. ]+(inc|incorporated|corp|corporation|co|company|llc|l l c|ltd|limited|pbc|plc|lp)[.]?$', '')") }} as name_key,
    initcap(i.city) as city,
    i.state_or_country,
    initcap(i.state_or_country_name) as state_or_country_name,
    i.entity_type,
    safe_cast(nullif(i.year_of_incorporation, '') as int64) as year_of_incorporation,
    o.industry_group,
    nullif(o.revenue_range, '') as revenue_range,
    safe.parse_date('%Y-%m-%d', o.first_sale_date) as first_sale_on,
    o.is_equity = 'true' as is_equity,
    o.is_debt = 'true' as is_debt,
    lower(o.total_offering_amount) = 'indefinite' as is_indefinite,
    safe_cast(o.total_offering_amount as numeric) as amount_offered,
    safe_cast(o.total_amount_sold as numeric) as amount_sold,
    safe_cast(o.total_investors as int64) as investors
from {{ source('raw', 'sec_form_d_offerings') }} o
join issuers i using (quarter, accession_number)
