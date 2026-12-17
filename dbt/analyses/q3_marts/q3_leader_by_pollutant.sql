-- Pregunta 3: ¿qué comarca lidera cada contaminante? Cuántos meses fue la número 1.
select
    pollutant,
    county,
    count(*) as months_first,
    cast(avg(avg_value) as decimal(10, 2)) as avg_value_when_first
from {{ ref('mart_county_monthly') }}
where county_rank = 1
group by pollutant, county
order by pollutant, months_first desc
