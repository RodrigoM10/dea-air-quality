-- Las horas medidas del mart de superaciones son las mismas que las del hecho, por contaminante y mes:
-- ningún join (estación vigente, comarca) perdió ni duplicó horas.
with mart as (
    select pollutant, year_month, sum(hours_measured) as mart_hours
    from {{ ref('mart_exceedances_monthly') }}
    group by pollutant, year_month
),

fact as (
    select fct.pollutant, dates.year_month, count(*) as fact_hours
    from {{ ref('fct_measurement_hourly') }} as fct
    inner join {{ ref('dim_pollutant') }} as pollutants
        on fct.pollutant = pollutants.pollutant
    inner join {{ ref('dim_date') }} as dates
        on fct.measurement_date = dates.date_day
    where pollutants.has_hourly_limit
    group by fct.pollutant, dates.year_month
)

select
    coalesce(mart.pollutant, fact.pollutant) as pollutant,
    coalesce(mart.year_month, fact.year_month) as year_month,
    mart.mart_hours,
    fact.fact_hours
from mart
full outer join fact
    on mart.pollutant = fact.pollutant
    and mart.year_month = fact.year_month
where coalesce(mart.mart_hours, 0) <> coalesce(fact.fact_hours, 0)
