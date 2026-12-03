-- A kill is always by one side on the other. Team kills and deaths with no attacker are not kills.
select *
from {{ ref('fct_kills') }}
where attacker_side = victim_side or attacker_number is null
