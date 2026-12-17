-- Pregunta 4: ¿el polo petroquímico de Tarragona tiene más H2S, SO2 o benceno que el resto de Cataluña?
-- Una fila por contaminante y mes, con los dos grupos lado a lado (agregación condicional).
-- Solo contaminantes que mide al menos una estación del polo ese mes. El grupo sale de dim_station.
with hours as (
    select
        fct.pollutant,
        dates.year_month,
        stations.station_group,
        fct.station_id,
        fct.value
    from {{ ref('fct_measurement_hourly') }} as fct
    inner join {{ ref('dim_station') }} as stations
        on fct.station_key = stations.station_key
    inner join {{ ref('dim_date') }} as dates
        on fct.measurement_date = dates.date_day
),

monthly as (
    select
        pollutant,
        year_month,
        count(distinct case when station_group = 'petrochemical' then station_id end) as petrochemical_stations,
        count(distinct case when station_group = 'rest' then station_id end) as rest_stations,
        avg(case when station_group = 'petrochemical' then value end) as petrochemical_avg,
        avg(case when station_group = 'rest' then value end) as rest_avg,
        max(case when station_group = 'petrochemical' then value end) as petrochemical_max,
        max(case when station_group = 'rest' then value end) as rest_max
    from hours
    group by pollutant, year_month
)

select
    monthly.year_month,
    monthly.pollutant,
    pollutants.unit,
    monthly.petrochemical_stations,
    monthly.rest_stations,
    cast(monthly.petrochemical_avg as decimal(10, 2)) as petrochemical_avg,
    cast(monthly.rest_avg as decimal(10, 2)) as rest_avg,
    -- Cuántas veces más alto es el promedio del polo. Vacío si el resto no mide ese contaminante.
    cast(monthly.petrochemical_avg / nullif(monthly.rest_avg, 0) as decimal(12, 2)) as petrochemical_to_rest_ratio,
    cast(monthly.petrochemical_max as decimal(10, 2)) as petrochemical_max,
    cast(monthly.rest_max as decimal(10, 2)) as rest_max
from monthly
inner join {{ ref('dim_pollutant') }} as pollutants
    on monthly.pollutant = pollutants.pollutant
where monthly.petrochemical_stations > 0
