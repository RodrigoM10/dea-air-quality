{#
    Falla con las filas cuyo valor queda fuera de [min_value, max_value].
    Los nulos no se evalúan: para eso está not_null.
#}
{% test value_between(model, column_name, min_value, max_value) %}
    select {{ column_name }}
    from {{ model }}
    where {{ column_name }} < {{ min_value }}
       or {{ column_name }} > {{ max_value }}
{% endtest %}