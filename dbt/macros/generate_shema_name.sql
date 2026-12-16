{#
    Todos los modelos van al schema del target .
    Las capas se separan por prefijo: stg_, int_, dim_/fct_, mart_.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ target.schema }}
{%- endmacro %}
