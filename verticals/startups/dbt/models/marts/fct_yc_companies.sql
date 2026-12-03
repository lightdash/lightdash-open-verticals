-- One row per launched YC company, with its batch, status, industry, where it is and whether it works on AI.
with companies as (
    select * from {{ ref('stg_yc_companies') }}
),

first_location as (
    select
        company_id,
        trim(split(all_locations, ';')[offset(0)]) as location
    from companies
    where all_locations is not null
)

select
    c.company_id,
    c.company,
    c.one_liner,
    c.batch,
    b.batch_code,
    b.year as batch_year,
    b.season,
    b.batch_start,
    b.batch_order,
    b.is_upcoming,
    c.status,
    case c.status when 'Active' then 1 when 'Acquired' then 2 when 'Public' then 3 when 'Inactive' then 4 end as status_order,
    c.industry,
    c.subindustry,
    -- AI: an AI tag, or AI words in the one-line description. Tags alone miss older companies tagged only
    -- "Machine Learning" in their text.
    regexp_contains(concat(' | ', ifnull(c.tags, ''), ' | '),
        r' \| (AI|Artificial Intelligence|Generative AI|Machine Learning|AI Assistant|AIOps|Conversational AI|Computer Vision|NLP|Deep Learning|LLM|AI-Enhanced Learning|AI Agents?) \| ')
        or regexp_contains(lower(ifnull(c.one_liner, '')), r'\bai\b|artificial intelligence|machine learning|\bllms?\b|\bagents?\b|\bagentic\b|\bgpt|generative')
        as is_ai,
    c.team_size,
    case
        when c.team_size is null then 'Not known'
        when c.team_size <= 2 then '1 to 2'
        when c.team_size <= 10 then '3 to 10'
        when c.team_size <= 50 then '11 to 50'
        when c.team_size <= 250 then '51 to 250'
        when c.team_size <= 1000 then '251 to 1,000'
        else 'Over 1,000'
    end as team_size_band,
    case
        when c.team_size is null then 7
        when c.team_size <= 2 then 1
        when c.team_size <= 10 then 2
        when c.team_size <= 50 then 3
        when c.team_size <= 250 then 4
        when c.team_size <= 1000 then 5
        else 6
    end as team_size_band_order,
    l.location,
    case trim(array_reverse(split(l.location, ','))[offset(0)])
        when 'USA' then 'United States'
        when 'US' then 'United States'
        else trim(array_reverse(split(l.location, ','))[offset(0)])
    end as country,
    trim(split(l.location, ',')[offset(0)]) as city,
    c.stage,
    c.top_company as is_top_company,
    c.is_hiring,
    c.nonprofit as is_nonprofit,
    c.launched_at,
    c.website,
    c.yc_url,
    c.tags,
    coalesce(h.hn_launches, 0) as hn_launches,
    coalesce(h.hn_launches, 0) > 0 as has_launched_on_hn,
    if(coalesce(h.hn_launches, 0) > 0, 'Launched on Hacker News', 'No Launch HN post') as hn_launch_group,
    coalesce(d.form_d_raises, 0) as form_d_raises,
    coalesce(d.form_d_raises, 0) > 0 as has_filed_form_d,
    d.form_d_amount_sold,
    if(coalesce(d.form_d_raises, 0) > 0, 'Filed a Form D', 'No Form D raise') as form_d_group
from companies c
left join {{ ref('dim_batches') }} b using (batch)
left join first_location l using (company_id)
left join (
    select company_id, count(*) as hn_launches
    from {{ ref('fct_hn_launches') }}
    where company_id is not null
    group by company_id
) h using (company_id)
left join (
    select company_id, count(*) as form_d_raises, sum(amount_sold) as form_d_amount_sold
    from {{ ref('fct_form_d_raises') }}
    where company_id is not null
    group by company_id
) d using (company_id)
