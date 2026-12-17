-- Pregunta 4: ¿el SO2 del polo está cerca del límite? Máximo mensual contra el límite horario (350).
select
    exceedances.year_month,
    exceedances.station_name,
    exceedances.max_value,
    exceedances.hourly_limit,
    cast(100.0 * exceedances.max_value / exceedances.hourly_limit as decimal(5, 1)) as pct_of_limit
from {{ ref('mart_exceedances_monthly') }} as exceedances
where exceedances.pollutant = 'SO2'
    and exceedances.station_group = 'petrochemical'
order by exceedances.year_month, exceedances.max_value desc
