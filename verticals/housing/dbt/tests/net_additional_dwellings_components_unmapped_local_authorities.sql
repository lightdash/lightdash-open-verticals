{{ config(severity='warn') }}
-- Local-authority-level codes in stg_net_additional_dwellings_components that are unmapped or split in
-- int_local_authority_current. Warns so the count shows in the build output;
-- fact models decide what to do with these rows.
{{ unmapped_local_authority_codes(ref('stg_net_additional_dwellings_components')) }}
