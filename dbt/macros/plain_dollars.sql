{# Cents as dollars with no thousands separators, the way the Python notes print Money. #}
{% macro plain_dollars(cents) -%}
    case when {{ cents }} < 0 then '-' else '' end || (abs({{ cents }}) // 100)
        || '.' || lpad((abs({{ cents }}) % 100)::varchar, 2, '0')
{%- endmacro %}
