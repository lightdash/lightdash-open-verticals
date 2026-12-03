-- One row per Launch HN post, matched to the YC company it launched where that is clear.
-- A post with a batch code in its title matches a company in that batch whose name (or former name or page
-- slug) normalises to the same text. A post without a code matches only when exactly one company has that name
-- and its batch started before the post. Posts that match no company, or more than one, keep a null company_id.
with posts as (
    select
        *,
        -- Spring batches are coded X (2025) or P (2026) on Hacker News; dim_batches uses X.
        regexp_replace(batch_code, r'^P', 'X') as batch_code_key,
        {{ normalise_name('launched_name') }} as name_key
    from {{ ref('stg_hn_launches') }}
),

candidates as (
    select
        p.post_id,
        n.company_id,
        b.batch_code,
        b.batch_start
    from posts p
    join {{ ref('stg_yc_company_names') }} n on n.name_key = p.name_key and p.name_key != ''
    join {{ ref('stg_yc_companies') }} c on c.company_id = n.company_id
    join {{ ref('dim_batches') }} b on b.batch = c.batch
    where (p.batch_code_key is not null and b.batch_code = p.batch_code_key)
       or (p.batch_code_key is null and b.batch_start <= date(p.posted_at))
),

matched as (
    select post_id, any_value(company_id) as company_id
    from (select distinct post_id, company_id from candidates)
    group by post_id
    having count(*) = 1
)

select
    p.post_id,
    p.title,
    p.launched_name,
    p.batch_code as batch_code_in_title,
    m.company_id,
    m.company_id is not null as is_matched,
    if(m.company_id is not null, 'YC company', 'Not matched to a YC company') as match_group,
    p.points,
    p.comments,
    p.posted_at,
    extract(year from p.posted_at) as posted_year,
    date_diff(date(p.posted_at), b.batch_start, day) as days_after_batch_start,
    p.author,
    p.link,
    p.hn_url
from posts p
left join matched m using (post_id)
left join {{ ref('stg_yc_companies') }} c on c.company_id = m.company_id
left join {{ ref('dim_batches') }} b on b.batch = c.batch
