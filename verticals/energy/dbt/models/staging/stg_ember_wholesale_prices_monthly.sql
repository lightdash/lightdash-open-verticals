-- Ember's European wholesale electricity prices as loaded: one row per country and month, in euros per MWh.
select iso3 as country_code, country, month as month_start, price_eur_per_mwh
from {{ source('raw', 'ember_wholesale_prices_monthly') }}
