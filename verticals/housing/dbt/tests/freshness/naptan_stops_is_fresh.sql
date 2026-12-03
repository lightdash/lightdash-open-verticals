{{ config(tags=['freshness']) }}
-- NaPTAN is a live dataset: local authorities publish changes to their stops through the day, so
-- the newest change is normally hours old. Fails if no active stop has changed in 30 days.
select max(date(modification_datetime)) as newest_change
from {{ ref('stg_naptan_stops') }}
having max(date(modification_datetime)) is null
    or date_diff(current_date(), max(date(modification_datetime)), day) > 30
