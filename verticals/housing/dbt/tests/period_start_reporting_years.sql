-- A reporting year (DESNZ energy, whose electricity year runs February to January and gas year
-- mid-May to mid-May) is sorted by 1 January of the labelled year.
{{ check_period_pairs([
    {'model': 'stg_energy_consumption_lsoa', 'label': '2024', 'start': '2024-01-01', 'type': 'reporting_year'},
    {'model': 'stg_energy_consumption_lsoa', 'label': '2015', 'start': '2015-01-01', 'type': 'reporting_year'},
]) }}
