-- In every neighbourhood where the base is 10 or more, the rating shares (A to G) add up to one, and so do the property age
-- shares; each share is its count over the rated (or aged) certificates.
{%- set ratings = ['a', 'b', 'c', 'd', 'e', 'f', 'g'] %}
{%- set ages = energy_certificate_age_groups() %}
select lsoa_code, 'rating' as mix
from {{ ref('dim_neighbourhood') }}
where energy_certificates_rated_count >= 10
  and abs({% for r in ratings %}coalesce(energy_rating_{{ r }}_share, 0){{ ' + ' if not loop.last }}{% endfor %} - 1) > 1e-9

union all

select lsoa_code, 'rating count'
from {{ ref('dim_neighbourhood') }}
where energy_certificates_rated_count >= 10
  and {% for r in ratings %}energy_rating_{{ r }}_count{{ ' + ' if not loop.last }}{% endfor %} != energy_certificates_rated_count

union all

select lsoa_code, 'age'
from {{ ref('dim_neighbourhood') }}
where energy_certificates_aged_count >= 10
  and abs({% for a in ages %}coalesce(property_age_{{ a.key }}_share, 0){{ ' + ' if not loop.last }}{% endfor %} - 1) > 1e-9

union all

select lsoa_code, 'age count'
from {{ ref('dim_neighbourhood') }}
where energy_certificates_aged_count >= 10
  and {% for a in ages %}property_age_{{ a.key }}_count{{ ' + ' if not loop.last }}{% endfor %} != energy_certificates_aged_count
