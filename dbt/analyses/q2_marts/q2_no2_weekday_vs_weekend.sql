-- Pregunta 2: ¿el pico es por el tránsito? Día hábil contra fin de semana, por tipo de estación y hora.
select
    station_type,
    hour,
    max(case when day_type = 'weekday' then avg_value end) as weekday,
    max(case when day_type = 'weekend' then avg_value end) as weekend,
    cast(
        100.0 * (
            max(case when day_type = 'weekend' then avg_value end)
            / max(case when day_type = 'weekday' then avg_value end) - 1
        ) as decimal(6, 1)
    ) as pct_change_weekend
from {{ ref('mart_hourly_profile') }}
where pollutant = 'NO2'
group by station_type, hour
order by station_type, hour
