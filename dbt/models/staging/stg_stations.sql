with source as (
    select * from {{ source('raw', 'raw_stations') }}
)

select
    station_id || '-' || to_char(day, 'YYYY-MM-DD') as station_day_id,
    station_id,
    day as measurement_date,
    station_name,
    station_type,
    area_type,
    municipality_id,
    municipality,
    county_id,
    county,
    altitude,
    latitude,
    longitude
from source