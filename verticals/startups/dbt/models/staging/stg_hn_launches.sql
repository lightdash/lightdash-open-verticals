-- One row per Launch HN post. Titles look like "Launch HN: Onlook (YC W25) – An open-source tool for designers".
-- The batch code is W (winter), S (summer), F (fall), or X or P (spring); posts before about 2017 have none.
select
    object_id as post_id,
    title,
    nullif(url, '') as link,
    author,
    points,
    num_comments as comments,
    created_at as posted_at,
    trim(regexp_extract(title, r'^\s*Launch\s+HN:\s*(.+?)\s*(?:\(YC|[–—-]|$)')) as launched_name,
    regexp_extract(title, r'\(YC ([A-Z]\d{2})\)') as batch_code,
    'https://news.ycombinator.com/item?id=' || object_id as hn_url
from {{ source('raw', 'hn_launches') }}
