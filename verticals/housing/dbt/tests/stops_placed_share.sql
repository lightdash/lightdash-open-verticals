{{ config(severity='warn') }}
-- How many active NaPTAN stops are placed in a neighbourhood and how many are not, by reason, with the share of
-- all active stops. Warns on purpose, so the shares show in the build output; the README gives them.
select
    placement_status,
    count(*) as stops,
    round(count(*) / sum(count(*)) over (), 4) as share_of_stops
from {{ ref('int_stop_neighbourhood') }}
group by 1
