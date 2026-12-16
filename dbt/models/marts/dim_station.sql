-- Una fila por versión de estación (SCD2), lista para unir con el hecho por fecha.
-- La primera versión de cada estación se extiende hacia atrás (1900-01-01): el snapshot arrancó
-- en diciembre, pero los hechos empiezan antes y ningún atributo cambió en ese período (decisión 020).
-- La versión vigente se extiende hacia adelante (9999-12-31). Así el join es siempre
-- measurement_date >= valid_from and measurement_date < valid_to, sin nulos.
with versions as (
    select
        *,
        min(dbt_valid_from) over (partition by station_id) as first_valid_from
    from {{ ref('snap_stations') }}
),

-- Coordenadas y altitud actuales: no están en check_cols, en el snapshot quedan congeladas.
latest as (
    select
        station_id,
        latitude,
        longitude,
        altitude
    from {{ ref('int_stations_latest') }}
)

select
    versions.dbt_scd_id as station_key,
    versions.station_id,
    versions.station_name,
    versions.station_type,
    versions.area_type,
    versions.municipality_id,
    coalesce(groups.station_group, 'rest') as station_group,
    latest.latitude,
    latest.longitude,
    latest.altitude,
    case
        when versions.dbt_valid_from = versions.first_valid_from then cast('1900-01-01' as date)
        else cast(versions.dbt_valid_from as date)
    end as valid_from,
    coalesce(cast(versions.dbt_valid_to as date), cast('9999-12-31' as date)) as valid_to,
    versions.dbt_valid_to is null as is_current
from versions
left join latest
    on versions.station_id = latest.station_id
left join {{ ref('station_groups') }} as groups
    on versions.station_id = groups.station_id
