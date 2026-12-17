{#
    Falla con las combinaciones de columnas que aparecen más de una vez: la clave del grano de un mart.
    Es lo mismo que dbt_utils.unique_combination_of_columns, sin instalar el paquete.
#}
{% test unique_combination(model, columns) %}
    select
        {{ columns | join(', ') }},
        count(*) as repeated_rows
    from {{ model }}
    group by {{ columns | join(', ') }}
    having count(*) > 1
{% endtest %}
