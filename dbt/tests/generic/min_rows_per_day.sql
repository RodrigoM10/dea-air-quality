{#
    Falla con los días recientes que tienen menos de min_rows filas: un día publicado a medias por
    la API o cargado de forma incompleta.
    Solo mira los últimos last_days días antes del último día del modelo, los mismos que reprocesa
    el hecho incremental (lookback_days). Así un día viejo con pocas filas (una caída de la red ya
    revisada) no vuelve a fallar en cada corrida. Un día que no está no aparece en el group by:
    ese caso lo frena antes el extract (DataNotReadyError).

    Argumentos:
        min_rows: mínimo de filas por día.
        last_days: cuántos días antes del último se revisan (0 = solo el último).
#}
{% test min_rows_per_day(model, column_name, min_rows, last_days) %}
    with rows_per_day as (
        select
            {{ column_name }} as day,
            count(*) as n_rows
        from {{ model }}
        where {{ column_name }} >= (
            select {{ dbt.dateadd('day', -(last_days | int), 'max(' ~ column_name ~ ')') }}
            from {{ model }}
        )
        group by {{ column_name }}
    )

    select
        day,
        n_rows,
        {{ min_rows }} as min_rows
    from rows_per_day
    where n_rows < {{ min_rows }}
{% endtest %}
