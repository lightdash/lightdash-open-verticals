-- NaPTAN stop points in Great Britain, active ones only. Place stops by easting and northing: longitude
-- and latitude are blank on about 34,000 active rows that do have a grid reference. A stop point is an
-- access point, not a service, and a station has several rows (entrances, the station itself,
-- platforms), so count one stop type per mode. modification_datetime is published with and without
-- milliseconds; both parse here.
select
    atco_code,
    common_name,
    locality_name,
    easting,
    northing,
    longitude,
    latitude,
    stop_type,
    bus_stop_type,
    administrative_area_code,
    safe_cast(modification_datetime as datetime) as modification_datetime,
    status
from {{ source('raw', 'naptan_stops') }}
where status = 'active'
