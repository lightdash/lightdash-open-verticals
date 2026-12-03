-- A calendar year becomes 1 January.
{{ check_period_pairs([
    {'model': 'stg_ashe_earnings', 'label': '2022', 'start': '2022-01-01', 'type': 'calendar_year'},
    {'model': 'stg_ashe_earnings', 'label': '2002', 'start': '2002-01-01', 'type': 'calendar_year'},
]) }}
