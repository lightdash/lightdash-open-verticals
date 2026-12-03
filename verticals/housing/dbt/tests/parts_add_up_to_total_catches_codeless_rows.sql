-- The parts_add_up_to_total test on rows the publisher gave no code (new-town bodies, code-less
-- councils): a group whose parts miss its total must fail, and a group within tolerance must
-- not. Uses the house building tolerance from _facts.yml. Runs the test on a fixture and fails unless it reports exactly the wrong group.
{%- set fixture -%}
(
    select * from unnest([
        struct(cast(null as string) as area_code_published, 'Good new town' as area_name, 'all' as tenure, 100 as value, 1 as published_row_count),
        struct(cast(null as string), 'Good new town', 'private_enterprise', 60, 1),
        struct(cast(null as string), 'Good new town', 'housing_associations', 30, 1),
        struct(cast(null as string), 'Good new town', 'local_authority', 20, 1),
        struct(cast(null as string), 'Wrong new town', 'all', 100, 1),
        struct(cast(null as string), 'Wrong new town', 'private_enterprise', 300, 1),
        struct(cast(null as string), 'Wrong new town', 'housing_associations', 0, 1),
        struct(cast(null as string), 'Wrong new town', 'local_authority', 0, 1)
    ])
)
{%- endset %}
with reported as (
    {{ test_parts_add_up_to_total(
        model=fixture,
        measure='value',
        group_by=['area_name'],
        total_where="tenure = 'all'",
        parts_where="tenure != 'all'",
        tolerance='40 + 5 * (published_rows - 1)'
    ) }}
)

select 'expected only Wrong new town' as problem, (select count(*) from reported) as reported_groups
from (select 1)
where (select count(*) from reported) != 1
   or (select count(*) from reported where group_1 = 'Wrong new town') != 1
