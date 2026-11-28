# Calidad de datos: capa silver `indicadores.parquet`

Generado por `uv run python -m p3_planificacion_cpd.limpieza`. No editar a mano.

## Resumen

- **Filas:** 8131
- **cod_ine duplicados:** 0
- **cod_ine huérfanos respecto a municipios:** 0
- **clima_pendiente:** False
- **Corrección por altitud aplicada:** False
- **Coincidencia CCAA derivada vs. fuente:** 100.0 %
- **Códigos de cobertura descartados:** 48916
- **dist_ixp_km recalculadas con coordenadas corregidas:** 3548

## Columnas

Outliers: fuera de 1,5·IQR (k = 1.5), solo informativo.

| columna | tipo | nulos_pct | imputados_pct | minimo | mediana | maximo | outliers |
|---|---|---|---|---|---|---|---|
| cod_ine | str | 0.000 | — | — | — | — | — |
| nombre | str | 0.000 | — | — | — | — | — |
| cod_provincia | str | 0.000 | — | — | — | — | — |
| provincia | str | 0.000 | — | — | — | — | — |
| superficie_km2 | float64 | 0.000 | — | 0.012 | 34.886 | 1750.230 | 725.000 |
| lon | float64 | 0.000 | — | -18.007 | -3.235 | 4.283 | 88.000 |
| lat | float64 | 0.000 | — | 27.685 | 41.184 | 43.729 | 105.000 |
| cod_ccaa_ine | str | 0.000 | — | — | — | — | — |
| pct_renovable | float64 | 0.000 | — | 0.000 | 68.724 | 93.852 | 0.000 |
| salario_medio_eur | float64 | 0.000 | 0.025 | 24979.440 | 26177.280 | 35170.280 | 1649.000 |
| salario_medio_imputado | bool | 0.000 | — | — | — | — | — |
| pct_estudios_superiores | float64 | 0.000 | — | 23.600 | 31.800 | 45.500 | 1752.000 |
| precio_suelo_urbano_eur_m2 | float64 | 0.000 | 0.025 | 45.370 | 110.970 | 320.930 | 583.000 |
| precio_suelo_imputado | bool | 0.000 | — | — | — | — | — |
| precio_agua_eur_m3 | float64 | 0.000 | — | 1.090 | 1.090 | 1.090 | 0.000 |
| cobertura_ftth | float64 | 0.000 | — | 0.000 | 0.916 | 1.000 | 984.000 |
| cobertura_100mbps | float64 | 0.000 | — | 0.000 | 0.949 | 1.000 | 988.000 |
| cobertura_1gbps | float64 | 0.000 | — | 0.000 | 0.899 | 1.000 | 1114.000 |
| dist_subestacion_220kv_km | float64 | 0.000 | — | 0.046 | 16.101 | 226.770 | 296.000 |
| dist_subestacion_400kv_km | float64 | 0.000 | — | 0.046 | 26.904 | 1482.598 | 273.000 |
| dist_ixp_km | float64 | 0.000 | — | 0.466 | 179.941 | 1928.604 | 102.000 |
| dist_autopista_km | float64 | 0.000 | — | 0.063 | 9.221 | 162.180 | 328.000 |
| dist_aeropuerto_km | float64 | 0.000 | — | 0.806 | 48.829 | 145.252 | 56.000 |
| dist_puerto_km | float64 | 0.000 | — | 1.367 | 142.031 | 377.610 | 0.000 |
| dist_cpd_km | float64 | 0.000 | — | 0.281 | 94.840 | 304.774 | 72.000 |
| n_cpd_existentes | int64 | 0.000 | — | 0.000 | 0.000 | 18.000 | 33.000 |
| hay_cpd | bool | 0.000 | — | — | — | — | — |
| poblacion_50km | float64 | 0.000 | — | 11011.000 | 324383.000 | 7398996.000 | 661.000 |
| crecimiento_10a_pct | float64 | 0.172 | — | -67.399 | -3.711 | 144.681 | 196.000 |
| pct_suelo_industrial | float64 | 0.000 | — | 0.000 | 0.000 | 54.264 | 1413.000 |
| pct_terreno_llano | float64 | 0.000 | — | 0.000 | 41.421 | 100.000 | 0.000 |
| pendiente_media_pct | float64 | 0.000 | — | 0.071 | 7.586 | 53.404 | 258.000 |
| estres_hidrico_score | float64 | 0.000 | 0.012 | 0.000 | 3.683 | 5.000 | 0.000 |
| estres_hidrico_cat | Int64 | 0.000 | — | 0.000 | 3.000 | 4.000 | 0.000 |
| estres_hidrico_label | string | 0.000 | — | — | — | — | — |
| estres_hidrico_imputado | bool | 0.000 | — | — | — | — | — |
| estres_hidrico_2050 | float64 | 0.000 | — | 0.000 | 4.591 | 5.000 | 276.000 |
| sismicidad_listado | bool | 0.000 | — | — | — | — | — |
| sismicidad_ab_g | float64 | 0.000 | — | 0.000 | 0.000 | 0.250 | 390.000 |
| estacion_aemet_cod | str | 0.000 | — | — | — | — | — |
| dist_estacion_km | float64 | 0.000 | — | 0.146 | 11.199 | 38.832 | 92.000 |
| temp_media_anual | float64 | 0.000 | — | 3.292 | 14.742 | 22.876 | 20.000 |
| temp_max_abs | float64 | 0.000 | — | 21.300 | 40.400 | 46.800 | 180.000 |
| dias_calor | float64 | 0.000 | — | 0.000 | 60.667 | 143.333 | 0.000 |

## Correcciones de coordenadas de IXP

| nombre | ciudad | lat_antes | lon_antes | lat_nueva | lon_nueva | fuente |
|---|---|---|---|---|---|---|
| ESpanix Barcelona Lower LAN | Barcelona | 40.603 | -2.916 | 41.387 | 2.169 | Centro de Barcelona (Plaça de Sant Jaume), coordenadas de referencia; PeeringDB da las de Irueste |
| ESpanix Barcelona Upper LAN | Barcelona | 40.603 | -2.916 | 41.387 | 2.169 | Centro de Barcelona (Plaça de Sant Jaume), coordenadas de referencia; PeeringDB da las de Irueste |
| ESpanix Madrid Lower LAN | Madrid | 40.603 | -2.916 | 40.417 | -3.704 | Centro de Madrid (Puerta del Sol), coordenadas de referencia; PeeringDB da las de Irueste (66 km) |
| ESpanix Madrid Upper LAN | Madrid | 40.603 | -2.916 | 40.417 | -3.704 | Centro de Madrid (Puerta del Sol), coordenadas de referencia; PeeringDB da las de Irueste (66 km) |

## IXP a revisar (nombre con ciudad y coordenadas lejanas, sin corregir)

Ninguno.

## Notas

- `precio_agua_eur_m3` es un único valor nacional del INE, aplicado a todos los municipios.
- `precio_suelo_urbano_eur_m2` de Ceuta y Melilla se imputa con la provincia más cercana.
- `salario_medio_eur` de Ceuta y Melilla: media nacional ponderada por población.
- Clima: columnas a NaN mientras falte `data/bronze/aemet/clima_estaciones.parquet`.
- Decisiones registradas en `documentacion/bitacora.md`.
