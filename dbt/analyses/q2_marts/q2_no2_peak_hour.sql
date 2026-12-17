-- Pregunta 2: ¿a qué hora pica el NO2 por tipo de estación?
select
    station_type,
    day_type,
    hour,
    avg_value,
    stations
from {{ ref('mart_hourly_profile') }}
where pollutant = 'NO2'
    and hour_rank = 1
order by station_type, day_type
