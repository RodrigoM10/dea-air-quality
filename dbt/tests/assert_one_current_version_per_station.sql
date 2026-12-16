-- Cada estación tiene exactamente una versión vigente (dbt_valid_to vacío).
-- Devuelve las estaciones con más de una: si devuelve 0 filas, el test pasa.
select
    station_id,
    count(*) as current_versions
from {{ ref('snap_stations') }}
where dbt_valid_to is null
group by station_id
having count(*) > 1
