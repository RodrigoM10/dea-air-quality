with source as (
    select * from {{ source('raw', 'raw_measurements') }}
)

select
    station_id
    || '-' || pollutant
    || '-' || to_char(day, 'YYYY-MM-DD')
    || '-' || lpad(cast(hour as varchar), 2, '0') as measurement_id,
    station_id,
    pollutant,
    cast(pollutant_code as integer) as pollutant_code,
    day as measurement_date,
    hour,
    value,
    unit
from source