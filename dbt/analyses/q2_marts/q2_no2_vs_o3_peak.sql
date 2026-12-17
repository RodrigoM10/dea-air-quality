-- Pregunta 2: NO2 contra O3. Hora pico de cada uno en días hábiles, por tipo de estación.
select
    pollutant,
    station_type,
    hour as peak_hour,
    avg_value
from {{ ref('mart_hourly_profile') }}
where pollutant in ('NO2', 'O3')
    and day_type = 'weekday'
    and hour_rank = 1
order by station_type, pollutant
