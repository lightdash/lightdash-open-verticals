-- A financial year label becomes 1 April of its first year.
{{ check_period_pairs([
    {'model': 'stg_council_tax_levels', 'label': '1993-94', 'start': '1993-04-01', 'type': 'financial_year'},
    {'model': 'stg_net_additional_dwellings', 'label': '2001-02', 'start': '2001-04-01', 'type': 'financial_year'},
    {'model': 'stg_net_additional_dwellings_components', 'label': '2025-26', 'start': '2025-04-01', 'type': 'financial_year'},
    {'model': 'stg_house_building', 'label': '2025-26', 'start': '2025-04-01', 'type': 'financial_year'},
    {'model': 'stg_house_building', 'label': '1980-81', 'start': '1980-04-01', 'type': 'financial_year'},
]) }}
