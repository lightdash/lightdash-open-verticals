{{ config(tags=['freshness']) }}
-- Not a freshness check, but run with them (after the deploy) so it fails the weekly run without blocking it.
-- The crime copy on What makes a place expensive, and the crime metric descriptions, say British Transport
-- Police has published none since February 2025. If it publishes a month from then on, this fails: reword
-- that copy (tests/test_places_content.py holds the sentence) and then move the date here.
select month
from {{ ref('int_police_force_coverage') }}
where is_transport_police_published
  and month >= date '2025-02-01'
group by month
