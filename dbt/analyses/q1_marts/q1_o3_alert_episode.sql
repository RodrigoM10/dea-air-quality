-- Pregunta 1: horas de O3 sobre el umbral de alerta (240 µg/m3). Lee el hecho: el mart no guarda horas sueltas.
select
    fct.station_id,
    stations.station_name,
    fct.measurement_date,
    fct.hour,
    fct.value
from {{ ref('fct_measurement_hourly') }} as fct
inner join {{ ref('dim_station') }} as stations
    on fct.station_key = stations.station_key
where fct.pollutant = 'O3'
    and fct.value > 240
order by fct.value desc
