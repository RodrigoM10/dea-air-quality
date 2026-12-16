{#
    dev y prod comparten el schema (no hay permiso para crear otro).
    Fuera de prod, cada tabla lleva el prefijo dev_: dev_stg_measurements vs stg_measurements.
    ref() resuelve al nombre con prefijo, así que dev nunca lee ni pisa tablas de prod.
#}
{% macro generate_alias_name(custom_alias_name=none, node=none) -%}
    {%- set name = custom_alias_name or node.name -%}
    {%- if target.name == 'prod' -%}
        {{ name }}
    {%- else -%}
        dev_{{ name }}
    {%- endif -%}
{%- endmacro %}
