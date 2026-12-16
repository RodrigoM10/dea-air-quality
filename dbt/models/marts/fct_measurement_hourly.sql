-- Hecho: una medición por estación, contaminante, día y hora.
-- Incremental por día: cada corrida recalcula los últimos lookback_days días a partir del último
-- día que ya tiene la tabla. delete+insert con unique_key = measurement_date borra esos días
-- enteros y los vuelve a insertar, igual que el load de Airflow (decisión 021).
{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='measurement_date',
        on_schema_change='fail',
        sort='measurement_date'
    )
}}

with measurements as (
    select *
    from {{ ref('stg_measurements') }}
    {% if is_incremental() %}
    where measurement_date >= (
        select {{ dbt.dateadd('day', -var('lookback_days'), 'max(measurement_date)') }}
        from {{ this }}
    )
    {% endif %}
)

select
    measurements.measurement_id,
    stations.station_key,
    measurements.station_id,
    stations.municipality_id,
    measurements.pollutant,
    measurements.measurement_date,
    measurements.hour,
    measurements.value
from measurements
-- La versión de la estación vigente el día de la medición.
left join {{ ref('dim_station') }} as stations
    on measurements.station_id = stations.station_id
    and measurements.measurement_date >= stations.valid_from
    and measurements.measurement_date < stations.valid_to
