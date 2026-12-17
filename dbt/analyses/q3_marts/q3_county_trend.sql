-- Pregunta 3: tendencia mensual del NO2 en las comarcas que más veces estuvieron entre las 3 primeras.
with top_counties as (
    select county_id
    from {{ ref('mart_county_monthly') }}
    where pollutant = 'NO2'
        and county_rank <= 3
    group by county_id
    order by count(*) desc
    limit 3
)

select
    county_monthly.year_month,
    county_monthly.county,
    county_monthly.avg_value,
    county_monthly.county_rank,
    county_monthly.pct_change_vs_previous_month
from {{ ref('mart_county_monthly') }} as county_monthly
inner join top_counties
    on county_monthly.county_id = top_counties.county_id
where county_monthly.pollutant = 'NO2'
order by county_monthly.county, county_monthly.year_month
