-- El hecho tiene las mismas filas por día que staging: el incremental no perdió ni duplicó nada.
-- El hecho reprocesa los días que no coinciden (decisión 029), así que si este test falla es
-- porque algo cambió entre el build del hecho y el test, o porque el modelo tiene un error.
with staging as (
    select measurement_date, count(*) as staging_rows
    from {{ ref('stg_measurements') }}
    group by measurement_date
),

fact as (
    select measurement_date, count(*) as fact_rows
    from {{ ref('fct_measurement_hourly') }}
    group by measurement_date
)

select
    coalesce(staging.measurement_date, fact.measurement_date) as measurement_date,
    staging.staging_rows,
    fact.fact_rows
from staging
full outer join fact
    on staging.measurement_date = fact.measurement_date
where coalesce(staging.staging_rows, 0) <> coalesce(fact.fact_rows, 0)
