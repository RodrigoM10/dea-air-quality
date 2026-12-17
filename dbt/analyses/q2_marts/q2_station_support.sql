-- Pregunta 2: control. Cuántas estaciones y mediciones respaldan cada tipo de estación.
select
    station_type,
    max(stations) as stations,
    sum(measurements) as measurements
from {{ ref('mart_hourly_profile') }}
where pollutant = 'NO2'
group by station_type
order by stations desc
