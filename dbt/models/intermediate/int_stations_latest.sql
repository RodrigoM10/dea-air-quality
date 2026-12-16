-- Último estado conocido de cada estación: la fila de su día más reciente.
-- El snapshot necesita una fila por estación (unique_key) y stg_stations tiene una por estación y día.
-- Se ordena por estación y no por el último día global: una estación que deja de informar
-- conserva su último estado en vez de desaparecer.
with ranked as (
    select
        *,
        row_number() over (
            partition by station_id
            order by measurement_date desc
        ) as day_rank
    from {{ ref('stg_stations') }}
)

select
    station_id,
    measurement_date,
    station_name,
    station_type,
    area_type,
    municipality_id,
    municipality,
    county_id,
    county,
    altitude,
    latitude,
    longitude
from ranked
where day_rank = 1
