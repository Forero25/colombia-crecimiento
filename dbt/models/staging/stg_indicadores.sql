-- Formato largo y limpio: un valor por país, indicador y año, solo para países (no agregados).
-- Sin las series de seeds/exclusiones.csv, que son errores de medición documentados.
select b.iso3, b.indicador, b.anio, b.valor
from {{ source('raw', 'banco_mundial') }} b
join {{ ref('stg_paises') }} p using (iso3)
left join {{ ref('exclusiones') }} x on x.iso3 = b.iso3 and x.indicador = b.indicador
where b.valor is not null and x.iso3 is null
