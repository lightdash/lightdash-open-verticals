-- The price year ends in September, so 2022 starts on 1 October 2021.
{{ check_period_pairs([
    {'model': 'stg_ons_affordability', 'label': '2022', 'start': '2021-10-01', 'type': 'year_ending_september'},
    {'model': 'stg_ons_affordability', 'label': '1997', 'start': '1996-10-01', 'type': 'year_ending_september'},
]) }}
