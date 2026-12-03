-- Guards the wiring of the future-link rule: the lookup must choose its links through the
-- links_in_force macro, which the made-up-links test covers only on its own. If the model
-- ever read the changes table unfiltered, a link dated after today (a planned
-- reorganisation) could be followed and its date would show here.
select published_code, current_code, first_link_date, last_link_date
from {{ ref('int_local_authority_current') }}
where first_link_date > current_date() or last_link_date > current_date()
