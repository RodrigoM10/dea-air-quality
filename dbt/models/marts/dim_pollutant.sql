-- Un contaminante por fila: los datos de referencia del seed más el código que usa la API.
with codes as (
    select
        pollutant,
        max(pollutant_code) as pollutant_code
    from {{ ref('stg_measurements') }}
    group by pollutant
)

select
    limits.pollutant,
    codes.pollutant_code,
    limits.unit,
    limits.hourly_limit,
    limits.max_value,
    limits.hourly_limit is not null as has_hourly_limit
from {{ ref('pollutant_limits') }} as limits
left join codes
    on limits.pollutant = codes.pollutant
