-- Each complete Christmas holds all 67 days from 1 November to 6 January for every series.
select series, season, count(*) as days
from {{ ref('fct_christmas_spending') }}
where is_complete_season and season < (select max(season) from {{ ref('fct_christmas_spending') }})
group by 1, 2
having count(*) != 67
