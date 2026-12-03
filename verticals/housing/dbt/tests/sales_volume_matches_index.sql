-- Standard sales counted from the sale file should agree with the official
-- index's published sales volumes, which count standard sales only. Compared
-- per local authority within each five-year period, for months older than a
-- year: every authority and period with at least 1,000 index sales must be
-- within 10% of the index.
--
-- Measured on 26 November 2026: 42 of about 1,900 authority-periods differ by
-- more than 5%, the largest by 13% (City of London, under 1,000 sales), and
-- none with 1,000 or more sales by more than 10%. The two sources are built
-- differently, so a few percent is expected; this test is there to catch a
-- missing year or a broken join, not to prove the sources identical.
--
-- Single months are not compared one by one. They drift by a few sales in
-- either direction, most likely because the index stops revising a month
-- after a year while the sale file keeps receiving late registrations.
select
    local_authority_code,
    cast(floor(extract(year from month) / 5) * 5 as int64) as period_start_year,
    sum(standard_sales_count) as sales_from_file,
    sum(index_sales_volume) as sales_in_index,
    safe_divide(sum(standard_sales_count), sum(index_sales_volume)) as ratio
from {{ ref('agg_local_authority_monthly') }}
where month < date_sub(date_trunc(current_date(), month), interval 12 month)
  and index_sales_volume > 0
group by 1, 2
having sum(index_sales_volume) >= 1000
   and abs(safe_divide(sum(standard_sales_count), sum(index_sales_volume)) - 1) > 0.10
