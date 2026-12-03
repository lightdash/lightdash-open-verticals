-- A daily series keeps its own date: Bank Rate on 6 February 2025. A mid-year population
-- estimate is the population on 30 June, labelled Mid-YYYY.
{{ check_period_pairs([
    {'model': 'stg_boe_rates', 'label': '2025-02-06', 'start': '2025-02-06', 'type': 'day'},
    {'model': 'stg_population_local_authority', 'label': 'Mid-2025', 'start': '2025-06-30', 'type': 'day'},
    {'model': 'stg_population_lsoa', 'label': 'Mid-2011', 'start': '2011-06-30', 'type': 'day'},
]) }}
