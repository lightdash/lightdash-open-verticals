-- One row per private fundraise filed on Form D, matched to a YC company where the name makes that clear.
-- A raise is a company (CIK) and its date of first sale: the first filing and its amendments. Amounts come from
-- the latest filing, which reports what has been sold so far.
-- A raise matches a YC company when the issuer's name (legal ending removed) normalises to a name only one YC
-- company has gone by, that name is at least four characters, the issuer is a corporation (as YC companies are),
-- the raise was filed no earlier than a year before the company's batch, and the issuer was incorporated no more
-- than four years before the batch nor after it.
with filings as (
    select
        *,
        concat(cik, '|', coalesce(cast(first_sale_on as string), filing_id)) as raise_id
    from {{ ref('stg_sec_form_d_raises') }}
    where filed_on is not null
),

raises as (
    select
        raise_id,
        min(filed_on) as filed_on,
        countif(is_amendment) as amendments,
        array_agg(filings order by filed_on desc, filing_id desc limit 1)[offset(0)] as latest
    from filings
    group by raise_id
),

unique_names as (
    select name_key, any_value(company_id) as company_id
    from (select distinct name_key, company_id from {{ ref('stg_yc_company_names') }})
    where length(name_key) >= 4
    group by name_key
    having count(*) = 1
),

matched as (
    select r.raise_id, u.company_id
    from raises r
    join unique_names u on u.name_key = r.latest.name_key
    join {{ ref('stg_yc_companies') }} c on c.company_id = u.company_id
    join {{ ref('dim_batches') }} b on b.batch = c.batch
    where r.filed_on >= date_sub(b.batch_start, interval 1 year)
      and r.latest.entity_type = 'Corporation'
      and r.latest.year_of_incorporation between b.year - 4 and b.year
)

select
    r.raise_id,
    r.latest.cik,
    r.latest.issuer,
    m.company_id,
    m.company_id is not null as is_yc,
    if(m.company_id is not null, 'YC company', 'Other company') as issuer_group,
    r.filed_on,
    extract(year from r.filed_on) as filed_year,
    r.latest.first_sale_on,
    date_diff(r.filed_on, b.batch_start, day) as days_after_batch_start,
    r.amendments,
    r.latest.industry_group,
    r.latest.revenue_range,
    r.latest.is_equity,
    r.latest.is_debt,
    case when r.latest.is_equity then 'Equity' when r.latest.is_debt then 'Debt' else 'Other' end as security_type,
    r.latest.is_indefinite,
    r.latest.amount_offered,
    r.latest.amount_sold,
    r.latest.investors,
    r.latest.city,
    r.latest.state_or_country,
    r.latest.state_or_country_name,
    r.latest.entity_type,
    r.latest.year_of_incorporation
from raises r
left join matched m using (raise_id)
left join {{ ref('stg_yc_companies') }} c on c.company_id = m.company_id
left join {{ ref('dim_batches') }} b on b.batch = c.batch
