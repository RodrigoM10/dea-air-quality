-- Pregunta 1: estaciones y meses con más horas sobre el límite.
select
    year_month,
    station_name,
    station_type,
    county,
    pollutant,
    hours_exceeding,
    pct_hours_exceeding,
    max_value
from {{ ref('mart_exceedances_monthly') }}
where hours_exceeding > 0
order by hours_exceeding desc, year_month
