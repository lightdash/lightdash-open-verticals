-- Dwellings started and completed in England, from building control returns, one row per
-- current authority, period (financial year from table 253 or calendar quarter from table
-- 253a), tenure and stage. Counts are additive, so rows published for an abolished authority
-- are summed into today's authority. Do not add financial years and quarters together: filter
-- on period_type. tenure all is the published total of the three tenures and is flagged
-- is_total: never add it to them (it can differ from their sum by rounding to 10). The ministry
-- says these counts undercount against net additional dwellings.
--
-- Rows the publisher lists twice (see KNOWN_REPEATS in loaders/sources/house_building.py):
-- * To 2009-10 and 2010 Q1, Sedgemoor and South Somerset appear twice, and West Somerset's code
--   is also given to South Shropshire. The extra rows sit in the sheet's Shropshire block, with
--   Shropshire's ministry codes, under Somerset names and ONS codes. They are identified below by
--   ministry code and ONS code together (the ministry codes alone are also used, correctly, by
--   North Shropshire, Oswestry and South Shropshire in 2008-09) and placed in Shropshire
--   (E06000051) with mapping_status inferred. The placement rests on a reconciliation against
--   the publisher's own county totals, not on anything the publisher says: with these rows,
--   Shropshire equals the published Shropshire county row within 10 in all 30 years from
--   1980-81 to 2009-10 (220 to 750 short without them), and Somerset equals the Somerset county row only
--   without them. The test fct_house_building_shropshire_matches_county fails if that stops.
--   A summed row is inferred when any part of it is; inferred_share says how much of its value
--   came from the inferred rows (0 on every other row), so a reader can see how much rests on
--   the inference. published_row_count is the number of published rows summed into a row.
-- * The April 2009 reorganisation: in 2009-10 and 2009 Q2 to 2010 Q1 the new unitaries
--   (Bedford, County Durham, Shropshire, Wiltshire and others) are published beside their old
--   districts, with different figures. Both are summed into the unitary, as the lookup says:
--   the publisher's England and county totals include both, so this is not a double count.
-- * Code-less rows (new-town bodies, the code-less twins of Milton Keynes, Peterborough and
--   Warrington, councils abolished before codes) are never placed.
{%- set shropshire_block = [('N3210', 'E07000188'), ('X3215', 'E07000189'), ('K3225', 'E07000191')] %}
with placed as (
    {{ place_in_current_authority(ref('stg_house_building')) }}
),

shropshire_block_inferred as (
    select * except (is_shropshire_block, current_code, current_name) replace (
        if(is_shropshire_block, shropshire.current_code, local_authority_code) as local_authority_code,
        if(is_shropshire_block, shropshire.current_name, local_authority_name) as local_authority_name,
        if(is_shropshire_block, 'inferred', mapping_status) as mapping_status
    )
    from (
        select
            *,
            coalesce(concat(publisher_code, ' ', area_code_published) in (
                {%- for publisher, code in shropshire_block %}'{{ publisher }} {{ code }}'{% if not loop.last %}, {% endif %}{% endfor -%}
            ), false) as is_shropshire_block
        from placed
    )
    -- a left join, so a missing lookup row leaves these rows inferred with no authority (which
    -- placed_only_when_status_is_placed fails on) instead of emptying the fact; the test
    -- int_local_authority_current_has_shropshire checks the row is there
    left join (
        select current_code, current_name
        from {{ ref('int_local_authority_current') }}
        where published_code = 'E06000051' and mapping_status = 'current'
    ) shropshire on true
),

summed as (
{{ sum_into_current_authority(
    'shropshire_block_inferred',
    keys=['period_start', 'period_type', 'period_label', 'tenure', 'stage'],
    measures=['value'],
    published=['area_code_published', 'publisher_code'],
    inferred_share_of='value'
) }}
)

select
    *,
    tenure = 'all' as is_total,
    -- the key Lightdash uses to keep totals right when this fact is joined beside another
    to_hex(md5(concat(coalesce(period_label, ''), '|', coalesce(local_authority_code, ''), '|', coalesce(area_code_published, ''), '|', coalesce(publisher_code, ''), '|', coalesce(area_name, ''), '|', coalesce(tenure, ''), '|', coalesce(stage, '')))) as house_building_id
from summed
