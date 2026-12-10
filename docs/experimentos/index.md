# Experimentos

Esta sección recoge **qué se probó** en el proyecto, **qué resultado dio** y **qué se decidió**: lo que funcionó y se quedó, lo que no funcionó y se descartó, y lo que se quedó con cambios. Cada experimento se planteó con una pregunta y se midió contra una referencia antes de decidir.

**Veredictos:** <span class="se-queda">Se queda</span> funciona y está en la plataforma · <span class="con-cambios">Con cambios</span> se quedó después de corregirlo · <span class="se-va">Se va</span> se probó y se descartó

## Qué se planteó { #plan }

| Área | Preguntas que se querían responder | Hipótesis |
|---|---|---|
| [Previsión eléctrica](prevision.md) | ¿Mejora la temperatura la previsión? ¿Qué modelo sirve a 10 años? ¿Competimos con REE? | H3 |
| [Nota de viabilidad](puntuacion.md) | ¿Qué pesos y escalas dan una nota coherente con el mercado? ¿Cuánto depende el ranking de los pesos? ¿Supera la nota a una referencia trivial? | H1, H2 |
| [Costes](costes.md) | ¿Aprendizaje automático o fórmulas? ¿Cómo dar un intervalo creíble? ¿Qué supuesto pesa más? ¿Cuánto influye el clima? | H4, H6 |
| [Validación con aprendizaje automático](validacion.md) | ¿Distinguen los indicadores dónde hay CPD en comunidades no vistas? ¿Aprende idoneidad o solo «gran ciudad»? | H5 |
| [Dashboard](dashboard.md) | ¿Qué tecnología de mapa? ¿Cómo hacerlo usable para alguien no técnico? | — |

## Resumen de resultados { #resumen }

| Id | Experimento | Resultado clave | Veredicto |
|---|---|---|---|
| P1 | [Temperatura en el modelo de consumo](prevision.md#temperatura) | Con la previsión de AEMET a 7 días, el error a 30 días baja un 19 % | <span class="se-queda">Se queda</span> |
| P2 | [Temperatura normal a partir del día 8 en la punta](prevision.md#punta) | Empeora la punta en veranos anómalos: se usa un modelo por horizonte | <span class="con-cambios">Con cambios</span> |
| P3 | [Holt-Winters para el precio a 10 años](prevision.md#precio) | Intervalo absurdo, de 3 a más de 7.000 €/MWh | <span class="se-va">Se va</span> |
| P4 | [Reversión a la media para el precio](prevision.md#precio) | Intervalo acotado y con sentido económico | <span class="se-queda">Se queda</span> |
| P5 | [Competir con REE a 1 día](prevision.md#ree) | REE es mejor (0,78 % frente a 2,04 %): el valor del modelo está a 30 días y 10 años | <span class="se-va">Se va</span> |
| N1 | [Primera versión de la nota](puntuacion.md#versiones) | Premiaba pueblos de montaña remotos (Capileira, 2.º) | <span class="se-va">Se va</span> |
| N2 | [Pesos revisados y transporte](puntuacion.md#versiones) | Percentil mediano de los CPD reales: de 24 a 81,3 | <span class="con-cambios">Con cambios</span> |
| N3 | [Conectividad y agua en la nota](puntuacion.md#integracion) | Percentil mediano de 81,3 a 91,0 | <span class="se-queda">Se queda</span> |
| N4 | [Escala absoluta para el agua](puntuacion.md#agua) | De 415 candidatos con nota 0 a ninguno | <span class="se-queda">Se queda</span> |
| N5 | [Escala absoluta para el peso en la red](puntuacion.md#potencia) | La potencia del CPD por fin cambia la nota | <span class="se-queda">Se queda</span> |
| N6 | [Estabilidad del ranking ante los pesos](puntuacion.md#estabilidad) | 8 de los 10 primeros resisten; el top 50 es un grupo, no un orden | <span class="se-queda">Se queda</span> |
| N7 | [Validación por municipio con referencia de población](puntuacion.md#validacion-nota) | La nota separa los CPD grandes igual que la población, no mejor | <span class="se-queda">Se queda</span> |
| N8 | [Nota de 1 a 10 en medios puntos](puntuacion.md#nota-1-10) | Muestra la precisión real; los decimales aparentaban más | <span class="se-queda">Se queda</span> |
| N9 | [Variables nuevas de contexto en la nota](puntuacion.md#contexto) | No entran: moverían el ranking aprobado sin validarlo | <span class="se-va">Se va</span> |
| C1 | [Aprendizaje automático para los costes](costes.md#enfoque) | Sin datos de costes reales con los que entrenar | <span class="se-va">Se va</span> |
| C2 | [Intervalo combinando todos los extremos](costes.md#intervalo) | Un caso que casi nunca ocurre: se sustituye por Monte Carlo | <span class="se-va">Se va</span> |
| C3 | [Intervalo por Monte Carlo](costes.md#intervalo) | Percentiles 5 y 95 de 200 simulaciones | <span class="se-queda">Se queda</span> |
| C4 | [Calibrar el coste por MW](costes.md#calibracion) | De 8,0 a 8,9 M€/MW con Turner & Townsend | <span class="con-cambios">Con cambios</span> |
| C5 | [Sensibilidad de los supuestos](costes.md#sensibilidad) | El precio eléctrico pesa 2,6 veces más que el coste de construir | <span class="se-queda">Se queda</span> |
| C6 | [Efecto del clima en el coste](costes.md#clima) | Del municipio más fresco al más cálido, la factura eléctrica sube un 14 % | <span class="se-queda">Se queda</span> |
| V1 | [Tres clasificadores frente a la prevalencia](validacion.md#modelos) | Random Forest: PR-AUC de 0,274, 44 veces la prevalencia | <span class="se-queda">Se queda</span> |
| V2 | [Validación espacial frente a aleatoria](validacion.md#espacial) | La aleatoria infla las métricas | <span class="se-queda">Se queda</span> |
| V3 | [Ampliar la etiqueta con OpenStreetMap](validacion.md#etiqueta) | De 34 a 51 municipios con CPD | <span class="se-queda">Se queda</span> |
| V4 | [Quitar las variables de «gran ciudad»](validacion.md#sensibilidad) | El PR-AUC casi no cambia: el modelo aprende dónde está el mercado | <span class="se-queda">Se queda</span> |
| V5 | [Variables de contexto en el clasificador](validacion.md#contexto) | El PR-AUC baja de 0,274 a 0,255 | <span class="se-va">Se va</span> |
| D1 | [Mapa con pydeck](dashboard.md#mapa) | 8.132 polígonos fluidos y selección con un clic | <span class="se-queda">Se queda</span> |
| D2 | [Web aparte con API](dashboard.md#web-aparte) | De 5 a 7 días más; se rediseña Streamlit | <span class="se-va">Se va</span> |
| D3 | [Pesos editables en el dashboard](dashboard.md#pesos) | Confundían y la nota dejaba de ser la validada | <span class="se-va">Se va</span> |
| D4 | [Requisitos del CPD como filtros](dashboard.md#requisitos) | Responde a lo que pide un cliente real | <span class="se-queda">Se queda</span> |

Las decisiones del proyecto, con su fecha y su motivo, están en la [bitácora](../09_gestion_proyecto.md#decisiones-de-la-integracion).
