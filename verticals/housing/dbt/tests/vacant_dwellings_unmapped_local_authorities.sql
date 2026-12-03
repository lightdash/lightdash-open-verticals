{{ config(severity='warn') }}
-- Local-authority-level codes in stg_vacant_dwellings that are unmapped or split in
-- int_local_authority_current. Warns so the count shows in the build output;
-- fct_empty_homes keeps these rows with no current authority.
{{ unmapped_local_authority_codes(ref('stg_vacant_dwellings')) }}
