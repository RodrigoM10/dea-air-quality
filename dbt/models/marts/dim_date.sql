-- Un día por fila, sin huecos, entre dim_date_start y dim_date_end (vars de dbt_project.yml).
-- date_spine es un macro que viene con dbt: arma la serie de fechas en cualquier base.
with days as (
    {{ dbt.date_spine(
        datepart='day',
        start_date="cast('" ~ var('dim_date_start') ~ "' as date)",
        end_date="cast('" ~ var('dim_date_end') ~ "' as date)"
    ) }}
),

typed as (
    select cast(date_day as date) as date_day
    from days
)

select
    date_day,
    cast(extract(year from date_day) as integer) as year,
    cast(extract(month from date_day) as integer) as month,
    to_char(date_day, 'YYYY-MM') as year_month,
    cast(extract(day from date_day) as integer) as day_of_month,
    -- extract(dow) va de 0 (domingo) a 6 (sábado); se pasa a 1 (lunes) a 7 (domingo).
    case
        when extract(dow from date_day) = 0 then 7
        else cast(extract(dow from date_day) as integer)
    end as day_of_week,
    extract(dow from date_day) in (0, 6) as is_weekend
from typed
