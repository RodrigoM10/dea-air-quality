-- Pregunta 4: el ratio de todo el período por contaminante (promedio de los meses).
select
    pollutant,
    count(*) as months,
    cast(avg(petrochemical_avg) as decimal(10, 2)) as petrochemical_avg,
    cast(avg(rest_avg) as decimal(10, 2)) as rest_avg,
    cast(avg(petrochemical_avg) / nullif(avg(rest_avg), 0) as decimal(12, 2)) as petrochemical_to_rest_ratio
from {{ ref('mart_petrochemical_vs_rest') }}
group by pollutant
order by petrochemical_to_rest_ratio desc
