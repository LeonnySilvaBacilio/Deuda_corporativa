# Diccionario de variables

Frecuencia: mensual.

| Variable | Definición | Unidad | Fuente | URL o endpoint |
|---|---|---|---|---|
| periodo | Mes de observación | AAAA-MM | Llave | - |
| unidad | Segmento y plazo del crédito | texto | Llave | - |
| segmento | Tipo de empresa deudora | texto | BCRP | https://estadisticas.bcrp.gob.pe/estadisticas/series/api/ |
| plazo | Plazo del préstamo | texto | BCRP | https://estadisticas.bcrp.gob.pe/estadisticas/series/api/ |
| tasa_corp | Tasa activa promedio en MN (TEA) | % anual | BCRP PN07801NM-PN07806NM | https://estadisticas.bcrp.gob.pe/estadisticas/series/api/ |
| tasa_ref | Tasa de referencia de política monetaria | % anual | BCRP PD04722MM | https://estadisticas.bcrp.gob.pe/estadisticas/series/api/ |
| bono_10y | Rendimiento del bono del gobierno a 10 años en S/ | % anual | BCRP PD31895MM | https://estadisticas.bcrp.gob.pe/estadisticas/series/api/ |
| morosidad | Morosidad de la banca múltiple, criterio contable SBS (cartera total) | % | SBS B-220512 | https://intranet2.sbs.gob.pe/estadistica/financiera/ |
| spread | tasa_corp - tasa_ref | puntos porcentuales | Cálculo propio | - |
| pendiente_curva | bono_10y - tasa_ref | puntos porcentuales | Cálculo propio | - |
| atipico_spread | 1 si el spread está fuera de 1.5 IQR de su unidad | 0/1 | Cálculo propio | - |
