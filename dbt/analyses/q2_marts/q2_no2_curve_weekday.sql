-- Pregunta 2: curva de 24 horas del NO2 en días hábiles, un tipo de estación por columna (para el gráfico).
select
    hour,
    max(case when station_type = 'traffic' then avg_value end) as traffic,
    max(case when station_type = 'background' then avg_value end) as background,
    max(case when station_type = 'industrial' then avg_value end) as industrial
from {{ ref('mart_hourly_profile') }}
where pollutant = 'NO2'
    and day_type = 'weekday'
group by hour
order by hour
