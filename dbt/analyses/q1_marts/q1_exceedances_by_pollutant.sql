-- Pregunta 1: ¿cuántas horas superan el límite horario, por contaminante?
select
    pollutant,
    max(hourly_limit) as hourly_limit,
    sum(hours_exceeding) as hours_exceeding,
    count(case when hours_exceeding > 0 then 1 end) as station_months_exceeding,
    max(max_value) as max_value
from {{ ref('mart_exceedances_monthly') }}
group by pollutant
order by hours_exceeding desc
