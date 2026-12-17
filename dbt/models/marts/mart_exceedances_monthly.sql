-- Pregunta 1: ¿cuántas horas superan el límite horario por estación, contaminante y mes?
-- Solo contaminantes con límite horario en el seed (NO2, O3, SO2). Superación = value > hourly_limit.
-- Una fila por estación, contaminante y mes. La estación se muestra con sus datos de hoy
-- (versión vigente): es un reporte por estación, no por tipo de estación.
with hours as (
    select
        fct.station_id,
        fct.pollutant,
        dates.year_month,
        pollutants.hourly_limit,
        fct.value
    from {{ ref('fct_measurement_hourly') }} as fct
    inner join {{ ref('dim_pollutant') }} as pollutants
        on fct.pollutant = pollutants.pollutant
    inner join {{ ref('dim_date') }} as dates
        on fct.measurement_date = dates.date_day
    where pollutants.has_hourly_limit
),

monthly as (
    select
        station_id,
        pollutant,
        year_month,
        hourly_limit,
        count(*) as hours_measured,
        sum(case when value > hourly_limit then 1 else 0 end) as hours_exceeding,
        max(value) as max_value
    from hours
    group by station_id, pollutant, year_month, hourly_limit
)

select
    monthly.year_month,
    monthly.station_id,
    stations.station_name,
    stations.station_type,
    stations.station_group,
    geography.county,
    monthly.pollutant,
    monthly.hourly_limit,
    monthly.hours_measured,
    monthly.hours_exceeding,
    cast(100.0 * monthly.hours_exceeding / monthly.hours_measured as decimal(5, 2)) as pct_hours_exceeding,
    cast(monthly.max_value as decimal(10, 2)) as max_value
from monthly
inner join {{ ref('dim_station') }} as stations
    on monthly.station_id = stations.station_id
    and stations.is_current
inner join {{ ref('dim_geography') }} as geography
    on stations.municipality_id = geography.municipality_id
