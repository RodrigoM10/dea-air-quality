-- Pregunta 3: resumen por provincia. Promedio ponderado por horas medidas de las comarcas de cada provincia.
select
    province,
    pollutant,
    count(distinct county_id) as counties,
    cast(sum(avg_value * hours_measured) / sum(hours_measured) as decimal(10, 2)) as avg_value
from {{ ref('mart_county_monthly') }}
where pollutant in ('NO2', 'O3', 'PM10')
group by province, pollutant
order by pollutant, avg_value desc
