{{ config(severity='warn') }}
-- Local-authority-level codes in stg_voa_council_tax_stock_property_type that are unmapped or split in
-- int_local_authority_current. Warns so the count shows in the build output;
-- fact models decide what to do with these rows.
{{ unmapped_local_authority_codes(ref('stg_voa_council_tax_stock_property_type')) }}
