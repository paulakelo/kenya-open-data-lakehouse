{% macro latest_bronze(source_name, table_name) %}
(
    SELECT *
    FROM {{ source(source_name, table_name) }}
    WHERE raw_run = (
        SELECT max(raw_run) FROM {{ source(source_name, table_name) }}
    )
)
{% endmacro %}
