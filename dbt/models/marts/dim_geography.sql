-- Un municipio por fila, con su comarca y su provincia.
-- Sale de todos los días de stg_stations (no solo del último), así cubre también
-- los municipios de versiones viejas de una estación. Si el nombre cambió, queda el más reciente.
with ranked as (
    select
        municipality_id,
        municipality,
        county_id,
        county,
        row_number() over (
            partition by municipality_id
            order by measurement_date desc
        ) as day_rank
    from {{ ref('stg_stations') }}
)

select
    municipality_id,
    municipality,
    county_id,
    county,
    -- Los dos primeros dígitos del código INE del municipio son la provincia.
    left(municipality_id, 2) as province_id,
    case left(municipality_id, 2)
        when '08' then 'Barcelona'
        when '17' then 'Girona'
        when '25' then 'Lleida'
        when '43' then 'Tarragona'
    end as province
from ranked
where day_rank = 1
