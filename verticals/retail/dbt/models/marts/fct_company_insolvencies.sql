-- Company insolvencies in Great Britain by month, country, kind of insolvency and industry, since January 2016.
-- Retail companies (industry division 47) carry the ONS retail sales sector they belong to, so insolvencies can
-- be set against sales in the semantic layer.
with newest as (
    select max(month) as newest_month from {{ ref('stg_company_insolvencies') }}
),

counted as (
    select
        month,
        register_location,
        case_type,
        sic_section,
        sic_division,
        sic_class,
        sum(insolvencies) as insolvencies
    from {{ ref('stg_company_insolvencies') }}
    group by 1, 2, 3, 4, 5, 6
)

select
    concat(cast(counted.month as string), '|', counted.register_location, '|', counted.case_type, '|', counted.sic_section, '|', counted.sic_division, '|', counted.sic_class)
        as insolvency_id,
    counted.month,
    extract(year from counted.month) as year,
    extract(month from counted.month) as month_of_year,
    format_date('%B', counted.month) as month_name,
    if(counted.register_location = 'Scotland', 'Scotland', 'England and Wales') as country,
    case counted.case_type
        when 'Compulsory Liquidation' then 'Compulsory liquidation'
        when 'Creditors Voluntary Liquidation' then 'Creditors\' voluntary liquidation'
        when 'In Administration' then 'Administration'
        when 'Corporate Voluntary Arrangement' then 'Company voluntary arrangement'
        when 'Administrative Receiver' then 'Receivership'
        else counted.case_type
    end as case_type,
    counted.sic_section,
    counted.sic_division,
    counted.sic_class,
    counted.sic_division = '47' as is_retail,
    case
        when counted.sic_division != '47' then null
        else coalesce(mapping.sector, 'Not known')
    end as retail_sector,
    case
        when counted.sic_division != '47' then null
        else coalesce(sectors.sector_group, 'Not known')
    end as retail_sector_group,
    extract(year from counted.month) < extract(year from newest.newest_month)
        or extract(month from newest.newest_month) = 12 as is_complete_year,
    counted.month = newest.newest_month as is_latest_month,
    counted.insolvencies
from counted
cross join newest
left join {{ ref('retail_sic_sectors') }} mapping on mapping.sic_class = counted.sic_class
left join {{ ref('ons_sectors') }} sectors on sectors.sector = mapping.sector
