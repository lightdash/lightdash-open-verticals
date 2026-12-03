-- Ofcom Connected Nations fixed broadband coverage, one row per output area (2021 areas for England,
-- Wales and Northern Ireland, 2022 for Scotland), all premises, under the published column names. Every
-- published share is its premises count over all_premises, times 100, to one decimal place: a share for
-- a larger area is the summed count over the summed all_premises, never an average of shares.
select
    output_area as output_area_code,
    * except (output_area)
from {{ source('raw', 'ofcom_broadband_coverage') }}
