-- Pregunta 4: polo petroquímico contra el resto en los contaminantes de la industria (H2S, SO2, benceno).
select
    year_month,
    pollutant,
    unit,
    petrochemical_stations,
    rest_stations,
    petrochemical_avg,
    rest_avg,
    petrochemical_to_rest_ratio,
    petrochemical_max,
    rest_max
from {{ ref('mart_petrochemical_vs_rest') }}
where pollutant in ('H2S', 'SO2', 'C6H6')
order by pollutant, year_month
