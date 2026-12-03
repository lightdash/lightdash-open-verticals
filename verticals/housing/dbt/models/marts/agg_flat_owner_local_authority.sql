-- One row per local authority in England and Wales: where the owner of a flat stands. The
-- average flat price in the newest month of the official house price index, against a year,
-- five years and ten years before and against its highest month on record (1995 onwards); the
-- extra needed to move up to a semi-detached house, now and five years ago; and, from the
-- investor mart, what the flat would let for and how often flats there resold at a loss.
-- Prices are averages for the authority, a guide to the area and not a valuation of one flat.
-- Nothing here is summed except the two counts of resales.
with hpi as (
    select area_code as local_authority_code, month, flat_price, semi_detached_price
    from {{ ref('fct_house_price_index') }}
    where is_england_wales_local_authority and flat_price is not null
),
bounds as (
    select max(month) as end_month from hpi
),
peak as (
    select local_authority_code, flat_price as flat_peak_price_gbp, month as flat_peak_month
    from hpi
    qualify row_number() over (partition by local_authority_code order by flat_price desc, month desc) = 1
),
letting as (
    select
        local_authority_code, period_label as rent_period_label, average_monthly_rent_gbp, gross_rental_yield,
        mortgage_rate_5yr_fixed_pct, mortgage_rate_month_label, yield_minus_mortgage_rate_points,
        resales, resales_at_a_loss, resale_period_label
    from {{ ref('agg_investor_local_authority') }}
    where property_type = 'Flat or maisonette'
)
select
    now.local_authority_code,
    format_date('%B %Y', bounds.end_month) as price_month_label,
    now.flat_price as flat_price_gbp,
    year_ago.flat_price as flat_price_1_year_earlier_gbp,
    five_ago.flat_price as flat_price_5_years_earlier_gbp,
    ten_ago.flat_price as flat_price_10_years_earlier_gbp,
    safe_divide(now.flat_price, year_ago.flat_price) - 1 as flat_price_change_1yr,
    safe_divide(now.flat_price, five_ago.flat_price) - 1 as flat_price_change_5yr,
    safe_divide(now.flat_price, ten_ago.flat_price) - 1 as flat_price_change_10yr,
    peak.flat_peak_price_gbp,
    peak.flat_peak_month,
    safe_divide(now.flat_price, peak.flat_peak_price_gbp) - 1 as flat_price_against_peak,
    now.semi_detached_price as semi_detached_price_gbp,
    safe_divide(now.semi_detached_price, five_ago.semi_detached_price) - 1 as semi_detached_price_change_5yr,
    now.semi_detached_price - now.flat_price as step_up_to_semi_detached_gbp,
    five_ago.semi_detached_price - five_ago.flat_price as step_up_to_semi_detached_5_years_earlier_gbp,
    letting.average_monthly_rent_gbp,
    letting.gross_rental_yield,
    letting.rent_period_label,
    letting.mortgage_rate_5yr_fixed_pct,
    letting.mortgage_rate_month_label,
    letting.yield_minus_mortgage_rate_points,
    coalesce(letting.resales, 0) as resales,
    coalesce(letting.resales_at_a_loss, 0) as resales_at_a_loss,
    letting.resale_period_label
from hpi now
cross join bounds
inner join peak on peak.local_authority_code = now.local_authority_code
left join hpi year_ago on year_ago.local_authority_code = now.local_authority_code and year_ago.month = date_sub(bounds.end_month, interval 1 year)
left join hpi five_ago on five_ago.local_authority_code = now.local_authority_code and five_ago.month = date_sub(bounds.end_month, interval 5 year)
left join hpi ten_ago on ten_ago.local_authority_code = now.local_authority_code and ten_ago.month = date_sub(bounds.end_month, interval 10 year)
left join letting on letting.local_authority_code = now.local_authority_code
where now.month = bounds.end_month
