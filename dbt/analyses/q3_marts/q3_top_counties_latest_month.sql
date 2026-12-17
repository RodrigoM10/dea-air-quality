-- Pregunta 3: las 5 comarcas con más NO2 en el último mes completo.
select
    county_rank,
    county,
    province,
    avg_value,
    stations,
    days_measured,
    pct_change_vs_previous_month
from {{ ref('mart_county_monthly') }}
where pollutant = 'NO2'
    and year_month = '2026-11'
    and county_rank <= 5
order by county_rank
