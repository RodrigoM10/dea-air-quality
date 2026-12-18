-- Hecho: una medición por estación, contaminante, día y hora.
-- Incremental por día: cada corrida recalcula
--   1) los últimos lookback_days días a partir del último día que ya tiene la tabla, y
--   2) cualquier día con distinta cantidad de filas en staging y en el hecho: un día de un
--      backfill (todavía no está en el hecho) o un día viejo recargado con más o menos filas.
-- delete+insert con unique_key = measurement_date borra esos días enteros y los vuelve a
-- insertar, igual que el load de Airflow (decisiones 021 y 029).
{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='measurement_date',
        on_schema_change='fail',
        sort='measurement_date'
    )
}}

{% if is_incremental() %}
-- Días cuya cantidad de filas no coincide entre staging y el hecho (misma comparación que el
-- test assert_fct_matches_staging). Un día que no está en el hecho tiene fact_rows nulo.
with staging_days as (
    select measurement_date, count(*) as staging_rows
    from {{ ref('stg_measurements') }}
    group by measurement_date
),

fact_days as (
    select measurement_date, count(*) as fact_rows
    from {{ this }}
    group by measurement_date
),

days_out_of_sync as (
    select staging_days.measurement_date
    from staging_days
    left join fact_days
        on staging_days.measurement_date = fact_days.measurement_date
    where fact_days.fact_rows is null
        or fact_days.fact_rows <> staging_days.staging_rows
),

measurements as (
{% else %}
with measurements as (
{% endif %}
    select *
    from {{ ref('stg_measurements') }}
    {% if is_incremental() %}
    where measurement_date >= (
        select {{ dbt.dateadd('day', -var('lookback_days'), 'max(measurement_date)') }}
        from {{ this }}
    )
    or measurement_date in (select measurement_date from days_out_of_sync)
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
