-- Overtime rounds still get a buy type, and are never called pistol rounds.
select *
from {{ ref('fct_round_sides') }}
where is_overtime and (buy_type is null or buy_type = 'Pistol round')
