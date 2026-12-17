-- Pregunta 2: ¿a qué hora pica cada contaminante en estaciones de tránsito, de fondo e industriales?
-- Una fila por contaminante, tipo de estación, tipo de día (hábil o fin de semana) y hora.
-- El tipo de estación es el de la versión vigente el día de cada medición (SCD2 vía station_key).
with hours as (
    select
        fct.pollutant,
        stations.station_type,
        case when dates.is_weekend then 'weekend' else 'weekday' end as day_type,
        fct.hour,
        fct.station_id,
        fct.value
    from {{ ref('fct_measurement_hourly') }} as fct
    inner join {{ ref('dim_station') }} as stations
        on fct.station_key = stations.station_key
    inner join {{ ref('dim_date') }} as dates
        on fct.measurement_date = dates.date_day
),

profile as (
    select
        pollutant,
        station_type,
        day_type,
        hour,
        count(*) as measurements,
        count(distinct station_id) as stations,
        avg(value) as avg_value
    from hours
    group by pollutant, station_type, day_type, hour
)

select
    profile.pollutant,
    pollutants.unit,
    profile.station_type,
    profile.day_type,
    profile.hour,
    profile.measurements,
    profile.stations,
    cast(profile.avg_value as decimal(10, 2)) as avg_value,
    -- 1 = la hora con el promedio más alto de ese contaminante, tipo de estación y tipo de día.
    rank() over (
        partition by profile.pollutant, profile.station_type, profile.day_type
        order by profile.avg_value desc
    ) as hour_rank
from profile
inner join {{ ref('dim_pollutant') }} as pollutants
    on profile.pollutant = pollutants.pollutant
