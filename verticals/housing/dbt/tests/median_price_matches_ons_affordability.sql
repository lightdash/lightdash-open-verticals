-- The hub's standard_sales_median_price_year_ending_september_gbp, our median sale price for
-- each local authority and year ending September, must agree with the ONS median price for the
-- same authority and year (median_price_gbp in fct_affordability, under the authority's own
-- current code): within 1.5% for
-- every authority in every settled year, which leaves out the two newest ONS years. Every
-- settled year must compare at least 300 authorities, so the test cannot pass by comparing
-- nothing.
--
-- Measured on 26 November 2026 (dev build, March 2026 ONS edition), 318 authorities, 1997 to
-- 2025. The ONS figure matches standard sales only, with an exact median (percentile_cont):
--   population and median          within 0.5%  within 1%  within 2%  within 5%  identical  worst
--   standard sales, exact             96.7%       97.9%      99.0%      99.9%      87.9%     7.0%
--   standard sales, approximate       96.4%       97.9%      99.0%      99.9%      83.5%     8.8%
--   all sales, exact                  65.7%       70.7%      82.2%      95.9%      56.8%    34.7%
--   all sales except type Other       63.1%       67.4%      79.7%      96.0%      55.7%    20.5%
-- ("Other" property type occurs only in additional-category sales, so standard sales already
-- leave it out.) For 1997 to 2023 (8,586 authority-years) 99.6% are within 0.5%, all but 3 are
-- within 1%, and the worst is 1.15% (Gateshead, 2023: 157,800 against 156,000); the tolerance
-- of 1.5% is that plus a small margin.
--
-- The two newest years are left out because their differences are of another size. Sales keep
-- being registered for many months after they happen, and the ONS figure was fixed when it was
-- published, while the sale file has kept growing since. Per year ending September, the share
-- within 1%, the worst difference and the mean signed difference:
--   1997 to 2022   99.7% to 100%   0.17% to 1.09%   -0.004% to +0.016%
--   2023           99.4%           1.15%            +0.013%
--   2024           94.7%           3.56%            +0.099%
--   2025           46.2%           6.96%            +1.19%
-- So the test leaves out the two newest years the ONS has published, whatever they are.
--
-- The tolerance applies only to authority-years with at least 100 standard sales. Below that,
-- one sale added or corrected in a later edition moves the median by more than the tolerance:
-- the November 2026 edition moved the Isles of Scilly (about 30 sales a year, the only
-- authority this small) to 1.75% out in 1997 and 1.72% out in 2021. Those rows must still
-- have a median, and still count towards the 300 authorities.
with standard_sales as (
    select
        local_authority_code,
        -- the calendar year's count, as the tolerance below was measured on
        extract(year from sale_date) as year,
        count(*) as standard_sales_count
    from {{ ref('fct_sales') }}
    where has_geography and sale_category = 'Standard'
    group by 1, 2
),

ons as (
    select local_authority_code, cast(period_label as int64) as year, median_price_gbp as ons_median_price_gbp
    from {{ ref('fct_affordability') }}
    where area_code_published = local_authority_code
),

compared as (
    select
        hub.local_authority_code,
        hub.year as year_ending_september,
        hub.standard_sales_median_price_year_ending_september_gbp as median_price_gbp,
        ons.ons_median_price_gbp,
        standard_sales.standard_sales_count,
        safe_divide(hub.standard_sales_median_price_year_ending_september_gbp, ons.ons_median_price_gbp) - 1 as difference
    from {{ ref('dim_local_authority_year') }} hub
    join ons using (local_authority_code, year)
    left join standard_sales using (local_authority_code, year)
    where ons.ons_median_price_gbp is not null
),

settled_years as (
    select year_ending_september
    from (select distinct year_ending_september from compared)
    qualify dense_rank() over (order by year_ending_september desc) > 2
),

settled as (
    select compared.*
    from compared
    join settled_years using (year_ending_september)
)

select local_authority_code, year_ending_september, median_price_gbp, ons_median_price_gbp, difference
from settled
where median_price_gbp is null
   or (standard_sales_count >= 100 and abs(difference) > 0.015)

union all

select 'fewer than 300 authorities compared', year_ending_september, null, null, null
from settled
group by year_ending_september
having countif(median_price_gbp is not null) < 300

union all

select 'no settled years', null, null, null, null
from (select 1)
where (select count(*) from settled_years) = 0
