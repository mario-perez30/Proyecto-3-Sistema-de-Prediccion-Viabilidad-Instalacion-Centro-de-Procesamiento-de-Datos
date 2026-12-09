> 🌐 **Castellano** · [English](en/06_cuadro_mandos.md) · [Català](ca/06_cuadro_mandos.md)

# 6. Informe de cuadro de mandos

## 6.1 Objetivo

El cuadro de mandos es la interfaz de decisión del proyecto: permite a un responsable de expansión, sin conocimientos técnicos, introducir las características del CPD, comparar municipios y ver previsiones y costes con su incertidumbre.

## 6.2 Usuarios y preguntas

| Usuario | Preguntas que debe poder responder |
|---|---|
| Dirección / expansión | ¿Qué municipios son los mejores? ¿Cuánto costará operar? ¿Cuándo se recupera la inversión? |
| Ingeniería | ¿Hay potencia y agua suficientes? ¿Qué peso tendrá el CPD sobre la red? |
| Sostenibilidad | ¿Huella de carbono? ¿Riesgo hídrico y ambiental? |

## 6.3 Estructura

Se lanza con `streamlit run app.py`. La lógica de cálculo está en módulos testeados (`cpd.viabilidad`, `cpd.simulador`); el dashboard (`cpd.dashboard`) solo presenta.

**Barra lateral (parámetros de la decisión)**

Lo esencial está siempre a la vista; el resto, en bloques plegados con valores por defecto razonables (decisión I13).

Arriba del todo hay un **selector de idioma** (Castellano, English, Català) que traduce todo el dashboard, con los números en el formato de cada idioma (decisión I14). Al elegir una refrigeración o un tamaño de referencia, el **PUE** pasa al típico de esa refrigeración (aire 1,50; evaporativa 1,25; adiabática 1,30; inmersión 1,08) y luego se puede ajustar a mano.

| Grupo | Controles | A la vista |
|---|---|---|
| CPD a instalar | Tamaño de referencia (edge, empresa o hyperscale, que rellena potencia, carga, Tier y refrigeración) y potencia TI (MW) | Sí |
| Zona | Comunidades y provincias (vacío = toda España) | Sí |
| Detalles técnicos del CPD | PUE, factor de carga, nivel Tier y refrigeración (aire, evaporativa, adiabática o inmersión) | Plegado |
| Requisitos del CPD | Renovable mínima de la comunidad, latencia máxima al punto neutro y WUE máximo; vacío = sin requisito. Excluyen municipios con su motivo | Plegado |
| Costes | Suelo comprado o alquilado, vida útil (5-30 años), ingreso por alquiler de potencia (€/kW/mes, para el ROI) y escenario de crisis eléctrica | Plegado |
| Filtros | Habitantes mínimos del municipio y a 50 km, y solo sistema peninsular | Plegado |
| Pesos de la nota | Las siete dimensiones (clima, energía, conectividad, talento, transporte, suelo y agua) y un botón para restablecer los pesos por defecto. Si alguna dimensión no tiene datos, se indica y su peso se reparte entre el resto | Plegado |

Los **peajes y cargos** ya no se piden: el mapa y el simulador usan los del modelo de costes (18 €/MWh), así que dan la misma cifra (decisión I16). El **modo daltónico** está junto a los controles del mapa.

Cualquier cambio recalcula al momento la puntuación de los 8.132 municipios.

**Página y secciones**

El dashboard es una sola página con estilo «Aurora» (fondo oscuro con degradados violeta y cian, tarjetas de cristal translúcido; `src/cpd/estilo.py` y `.streamlit/config.toml`). Arriba hay una **portada** con el título y tres cifras que cuentan hacia arriba (candidatos, mejor nota y municipios con CPD, calculadas con los filtros aplicados) y una **barra de navegación fija** con un enlace a cada una de las tres secciones. Es una herramienta para el usuario final: la calidad de los modelos no se muestra (sigue en `models/` y en la memoria técnica, secciones 4.7 y 4.13) y, de las previsiones de energía, solo queda la demanda nacional a 10 años dentro del simulador (decisión I16). Las secciones aparecen con una animación al llegar a ellas (Chrome y Edge; en otros navegadores se ven sin animar) y todas las animaciones se desactivan si el sistema pide reducir el movimiento.

| Sección | Contenido | Datos |
|---|---|---|
| 01 · Explora el mapa | Mapa de municipios clicable (coloreado por la nota de 1 a 10 o por la nota de una dimensión, con el interruptor «Ver CPD reales» que añade los CPD de PeeringDB), buscador por nombre y ficha del municipio: puntuación, puesto, radar de dimensiones, CAPEX y OPEX con rango bajo-central-alto, desglose por partidas, OPEX año a año, avisos de encaje, retorno de la inversión (ROI y años para recuperarla), energía y agua al año y dimensionamiento (parcela, racks, servidores y plantilla) y contexto del municipio (zona inundable, humedad, racha máxima, paro registrado, mayores de 65 y renta; no entra en la nota) | `cpd.mapa`, `cpd.ficha_costes`, `cpd.costes`, `data/processed/mapa_municipios.geojson` |
| 02 · Los mejores municipios | Indicadores (candidatos, mejor municipio y validación con los CPD reales), tabla del ranking con notas por dimensión, estabilidad ante los pesos («Puestos si cambian los pesos», P5-P95, y «Prob. top 10», de 500 combinaciones sorteadas; sección 4.9) y descarga en CSV | `cpd.viabilidad`, PeeringDB |
| 03 · Simulador de costes | Municipio elegido: puntuación y puesto, consumo anual, coste de la energía del año 1 (central y rango; es la partida «Energía» de la ficha del mapa), huella de carbono, peso en la demanda de su comunidad y en la punta, clima, distancia a la autovía y al aeropuerto, notas por dimensión, comparación con otros municipios y demanda eléctrica nacional a 10 años con y sin el CPD | `cpd.simulador`, `cpd.ficha_costes`, `models/precio`, `models/punta`, `models/consumo` |

La conectividad no tiene sección propia: es una dimensión de la puntuación y se ve en el mapa (coloreando por esa dimensión), en el radar de la ficha y en la tabla del ranking.

### Indicadores clave (KPI)

| KPI | Cálculo | Dónde |
|---|---|---|
| Puntuación y puesto | Análisis multicriterio (ver el informe de análisis, sección 4.9) | Ranking y Simulador |
| Consumo anual del CPD (GWh) | Potencia TI × factor de carga × PUE corregido por el clima del municipio × 8.760 h | Mapa y Simulador |
| Coste energético del año 1 (M€) | Partida de energía del modelo de costes: consumo × (precio previsto + 18 €/MWh de peajes y cargos); rango con los precios bajo y alto de la previsión | Mapa y Simulador |
| Peso del CPD en la demanda de su comunidad (%) | Consumo del CPD / demanda de los últimos 12 meses de la comunidad | Simulador |
| Peso del CPD en la punta (%) | Potencia TI × PUE corregido / punta máxima prevista del primer año completo | Simulador |
| Peso del CPD en la demanda nacional (%) | Consumo del CPD / demanda nacional prevista del primer año completo (Holt-Winters, sección 4.7) | Simulador |
| Huella de carbono (kt CO₂/año) | La del modelo de costes: consumo de red × factor nacional (0,12 t CO₂/MWh) corregido por la cuota renovable de la comunidad | Mapa y Simulador |
| Acceso por transporte (km) | Distancia en línea recta desde el centroide a la salida de autovía y al aeropuerto con vuelos regulares más cercanos | Simulador |
| Validación del ranking | Percentil mediano de los municipios con CPD reales y porcentaje en el 25 % superior; solo cuentan los CPD a 25 km o menos de un candidato | Ranking |
| Parecido al mercado (0-100) | Percentil, entre los 8.132 municipios, de la probabilidad fuera de muestra del Random Forest de la validación (sección 4.13); la ficha lo cruza con la nota (decisión I17) | Mapa y Ranking |
| Error de cada modelo | MAE, RMSE, MAPE y MASE del backtesting | Fuera del dashboard desde I14: `models/*/metricas.json` y sección 4.7 |
| CAPEX (M€) | Suma de edificio, conexión eléctrica, suelo y, si se piden, equipos TI y fotovoltaica (sección 4.12) | Mapa |
| OPEX anual (M€) | Energía con el precio previsto por Mario, agua, personal, mantenimiento y otros; con rango bajo-alto | Mapa |
| Coste total en la vida útil y CO₂ | CAPEX más la suma del OPEX de cada año; CO₂ con el factor nacional corregido por la cuota renovable de la comunidad | Mapa |
| Avisos de encaje | Conexión costosa, subestación de 400 kV lejana, riesgo hídrico y refuerzo sísmico | Mapa |
| ROI y recuperación | (Ingresos de la vida útil − coste total) / CAPEX, y años hasta que los ingresos menos el OPEX cubren el CAPEX. Ingreso anual = €/kW/mes × potencia TI × 12 × factor de carga | Mapa |
| Agua y dimensionamiento | Agua = energía de TI × WUE de la refrigeración (corregido por el clima); parcela, edificio, racks, servidores y plantilla según la potencia y la refrigeración (sección 4.12) | Mapa |

## 6.4 Estado

Implementado y fusionado en `desarrollo` (PR #15; transporte y zona de búsqueda, PR #18); la sección del mapa y la de costes se añaden en la integración del trabajo de Arnau Higueras, y el 04-12-2026 se rediseña como página única con estilo «Aurora» (decisión I12). Se ha probado sin navegador con `streamlit.testing.AppTest` (sin excepciones) y revisado en el navegador. Si faltan datos, el dashboard indica qué comando ejecutar (`python -m cpd descargar`).

La conectividad y el agua ya son dimensiones de la puntuación. El mapa carga el GeoJSON una sola vez y lo guarda en caché por combinación de colores, de modo que un clic no vuelve a construir los 8.000 polígonos. Pendiente: revisar el dashboard en el navegador con el clima descargado, porque hoy la dimensión de clima queda sin datos.
