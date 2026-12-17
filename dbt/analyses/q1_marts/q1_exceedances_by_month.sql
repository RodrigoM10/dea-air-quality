-- Pregunta 1: estacionalidad. Horas sobre el límite por mes y contaminante.
select
    year_month,
    pollutant,
    sum(hours_exceeding) as hours_exceeding,
    count(case when hours_exceeding > 0 then 1 end) as stations_exceeding,
    max(max_value) as max_value
from {{ ref('mart_exceedances_monthly') }}
group by year_month, pollutant
order by year_month, pollutant
