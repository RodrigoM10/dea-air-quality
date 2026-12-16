-- El hecho tiene las mismas filas por día que staging: el incremental no perdió ni duplicó nada.
-- Falla si se recargó en raw un día más viejo que la ventana del incremental (lookback_days):
-- se arregla corriendo el hecho con una ventana más grande o con --full-refresh.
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
