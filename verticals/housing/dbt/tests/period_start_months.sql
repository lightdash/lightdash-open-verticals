-- A month becomes its first day, in all four formats the publishers use: ISO dates (ONS rents),
-- dd/mm/yyyy (HM Land Registry), a month-end date (Bank of England) and YYYY-MM (police crime).
-- The police files hold only the last 36 months, so their labels are recent months: an old one leaves the data
-- (2023-10 did with the October 2026 edition) and the pair then fails for want of a row.
{{ check_period_pairs([
    {'model': 'stg_ons_rents', 'label': '2022-03-01', 'start': '2022-03-01', 'type': 'month'},
    {'model': 'stg_ons_rent_quartiles', 'label': '2026-01-01', 'start': '2026-01-01', 'type': 'month'},
    {'model': 'stg_hpi_repossessions', 'label': '01/03/2022', 'start': '2022-03-01', 'type': 'month'},
    {'model': 'stg_boe_rates', 'label': '2022-03-31', 'start': '2022-03-01', 'type': 'month'},
    {'model': 'stg_police_crime', 'label': '2026-09', 'start': '2026-09-01', 'type': 'month'},
    {'model': 'stg_police_force_months', 'label': '2026-09', 'start': '2026-09-01', 'type': 'month'},
]) }}
