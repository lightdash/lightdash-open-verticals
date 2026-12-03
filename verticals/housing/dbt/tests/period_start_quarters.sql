-- A quarter becomes the first day of the quarter. All four sources use calendar quarters
-- (2000 Q4 is October to December), in three label formats.
{{ check_period_pairs([
    {'model': 'stg_moj_possessions', 'label': '2003 Q3', 'start': '2003-07-01', 'type': 'quarter'},
    {'model': 'stg_house_building', 'label': '2026-Q2', 'start': '2026-04-01', 'type': 'quarter'},
    {'model': 'stg_house_building', 'label': '2005-Q1', 'start': '2005-01-01', 'type': 'quarter'},
    {'model': 'stg_planning_decisions', 'label': '1996 Q2', 'start': '1996-04-01', 'type': 'quarter'},
    {'model': 'stg_planning_decisions', 'label': '2000 Q4', 'start': '2000-10-01', 'type': 'quarter'},
    {'model': 'stg_planning_decisions_by_type', 'label': '1996 Q2', 'start': '1996-04-01', 'type': 'quarter'},
    {'model': 'stg_planning_decisions_by_type', 'label': '2000 Q4', 'start': '2000-10-01', 'type': 'quarter'},
]) }}
