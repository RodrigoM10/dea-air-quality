{#
    Falla con las mediciones que no se pueden creer: valor negativo, mayor que la cota física del
    contaminante (max_value del seed pollutant_limits) o en una unidad distinta de la del seed.
    La unidad se controla acá porque la cota solo vale en esa unidad: un CO en µg/m3 en vez de mg/m3
    es 1000 veces más grande y pasaría por un valor absurdo, o al revés, escondería uno.
    Los contaminantes que no están en el seed no se evalúan: para eso está el test relationships.

    Argumentos:
        pollutant_column: columna del modelo con el contaminante.
        unit_column: columna del modelo con la unidad.
        limits: modelo o seed con pollutant, unit y max_value (ref('pollutant_limits')).
#}
{% test value_in_pollutant_range(model, column_name, pollutant_column, unit_column, limits) %}
    select
        measurements.{{ pollutant_column }} as pollutant,
        measurements.{{ unit_column }} as unit,
        measurements.{{ column_name }} as value,
        limits.unit as expected_unit,
        limits.max_value,
        case
            when measurements.{{ column_name }} < 0 then 'negative'
            when measurements.{{ unit_column }} <> limits.unit then 'unit'
            else 'over_max'
        end as reason
    from {{ model }} as measurements
    inner join {{ limits }} as limits
        on measurements.{{ pollutant_column }} = limits.pollutant
    where measurements.{{ column_name }} < 0
       or measurements.{{ unit_column }} <> limits.unit
       or measurements.{{ column_name }} > limits.max_value
{% endtest %}
