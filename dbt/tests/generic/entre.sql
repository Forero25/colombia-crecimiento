{% test entre(model, column_name, min, max) %}
-- La primera columna repite el valor fuera de rango, para que ingesta/fallas_dbt.py lo muestre sin saber cuál era.
select {{ column_name }} as valor_fuera_de_rango, * from {{ model }}
where {{ column_name }} < {{ min }} or {{ column_name }} > {{ max }}
{% endtest %}
