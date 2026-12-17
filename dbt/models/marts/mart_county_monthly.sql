-- Pregunta 3: ranking de comarcas por contaminante y su tendencia mensual.
-- Una fila por comarca, contaminante y mes. La comarca sale del municipio que guarda el hecho
-- (el de la versión de la estación ese día).
with hours as (
    select
        geography.county_id,
        geography.county,
        geography.province,
        fct.pollutant,
        dates.year_month,
        fct.station_id,
        fct.measurement_date,
        fct.value
    from {{ ref('fct_measurement_hourly') }} as fct
    inner join {{ ref('dim_geography') }} as geography
        on fct.municipality_id = geography.municipality_id
    inner join {{ ref('dim_date') }} as dates
        on fct.measurement_date = dates.date_day
),

monthly as (
    select
        county_id,
        county,
        province,
        pollutant,
        year_month,
        count(*) as hours_measured,
        count(distinct station_id) as stations,
        count(distinct measurement_date) as days_measured,
        avg(value) as avg_value
    from hours
    group by county_id, county, province, pollutant, year_month
),

with_previous as (
    select
        *,
        -- Promedio de la misma comarca y contaminante en el mes anterior con datos.
        lag(avg_value) over (
            partition by county_id, pollutant
            order by year_month
        ) as previous_avg_value,
        -- 1 = la comarca con el promedio más alto de ese contaminante en ese mes.
        rank() over (
            partition by pollutant, year_month
            order by avg_value desc
        ) as county_rank
    from monthly
)

select
    with_previous.year_month,
    with_previous.county_id,
    with_previous.county,
    with_previous.province,
    with_previous.pollutant,
    pollutants.unit,
    with_previous.hours_measured,
    with_previous.stations,
    with_previous.days_measured,
    cast(with_previous.avg_value as decimal(10, 2)) as avg_value,
    with_previous.county_rank,
    cast(
        100.0 * (with_previous.avg_value - with_previous.previous_avg_value)
        / nullif(with_previous.previous_avg_value, 0)
        as decimal(12, 2)
    ) as pct_change_vs_previous_month
from with_previous
inner join {{ ref('dim_pollutant') }} as pollutants
    on with_previous.pollutant = pollutants.pollutant
