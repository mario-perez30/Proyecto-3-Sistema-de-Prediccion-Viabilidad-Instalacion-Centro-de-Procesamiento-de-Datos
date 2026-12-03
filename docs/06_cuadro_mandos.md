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

| Grupo | Controles |
|---|---|
| CPD a instalar | Potencia TI (MW), PUE, factor de carga y peajes y cargos (€/MWh) |
| Filtros | Habitantes mínimos del municipio; solo sistema peninsular; zona de búsqueda (comunidades y provincias) |
| Pesos | Las siete dimensiones: clima, energía, conectividad, talento, transporte, suelo y agua. Si alguna no tiene datos, se indica y su peso se reparte entre el resto |
| Costes (CAPEX y OPEX) | Tamaño de referencia (edge, empresa o hyperscale, que rellena potencia, carga, tier y refrigeración), nivel Tier, refrigeración (aire, evaporativa, adiabática o inmersión), suelo comprado o alquilado, vida útil (5-30 años) y escenario de crisis eléctrica |

Cualquier cambio recalcula al momento la puntuación de los 8.132 municipios.

**Página y secciones**

El dashboard es una sola página con estilo «Aurora» (fondo oscuro con degradados violeta y cian, tarjetas de cristal translúcido; `src/cpd/estilo.py` y `.streamlit/config.toml`). Arriba hay una **portada** con el título y tres cifras que cuentan hacia arriba (candidatos, mejor nota y municipios con CPD, calculadas con los filtros aplicados) y una **barra de navegación fija** con un enlace a cada sección. Las secciones aparecen con una animación al llegar a ellas (Chrome y Edge; en otros navegadores se ven sin animar) y todas las animaciones se desactivan si el sistema pide reducir el movimiento.

| Sección | Contenido | Datos |
|---|---|---|
| 01 · Explora el mapa | Mapa de municipios clicable (coloreado por la nota de 1 a 10 o por la nota de una dimensión, con el interruptor «Ver CPD reales» que añade los CPD de PeeringDB), buscador por nombre y ficha del municipio: puntuación, puesto, radar de dimensiones, CAPEX y OPEX con rango bajo-central-alto, desglose por partidas, OPEX año a año y avisos de encaje | `cpd.mapa`, `cpd.ficha_costes`, `cpd.costes`, `data/processed/mapa_municipios.geojson` |
| 02 · Los mejores municipios | Indicadores (candidatos, mejor municipio y validación con los CPD reales), tabla del ranking con notas por dimensión, estabilidad ante los pesos («Puestos si cambian los pesos», P5-P95, y «Prob. top 10», de 500 combinaciones sorteadas; sección 4.9) y descarga en CSV | `cpd.viabilidad`, PeeringDB |
| 03 · Simulador de costes | Municipio elegido: puntuación y puesto, consumo anual, coste de la energía (central y rango), huella de carbono, peso en la demanda de su comunidad y en la punta, clima, distancia a la autovía y al aeropuerto, notas por dimensión y comparación con otros municipios | `cpd.simulador`, `models/precio`, `models/punta` |
| 04 · Energía | Previsiones de demanda (90 días y 10 años), de punta (10 años) y de precio (10 años) con intervalo del 90 % | `models/consumo`, `models/punta`, `models/precio` |
| 05 · Calidad de los modelos | Métricas de backtesting de consumo, punta y precio frente a los modelos de referencia, y comparación de la punta con REE | `models/*/metricas.json` |

La conectividad no tiene sección propia: es una dimensión de la puntuación y se ve en el mapa (coloreando por esa dimensión), en el radar de la ficha y en la tabla del ranking.

### Indicadores clave (KPI)

| KPI | Cálculo | Dónde |
|---|---|---|
| Puntuación y puesto | Análisis multicriterio (ver el informe de análisis, sección 4.9) | Ranking y Simulador |
| Consumo anual del CPD (GWh) | Potencia TI × factor de carga × PUE × 8.760 h | Simulador |
| Coste energético anual (M€) | Consumo × (precio previsto del primer año completo + peajes); escenarios optimista, central y pesimista | Simulador |
| Peso del CPD en la demanda de su comunidad (%) | Consumo del CPD / demanda de los últimos 12 meses de la comunidad | Simulador |
| Peso del CPD en la punta (%) | Potencia TI × PUE / punta máxima prevista del primer año completo | Simulador |
| Huella de carbono (kt CO₂/año) | Consumo × 0,12 t CO₂/MWh (factor orientativo del sistema) | Simulador |
| Acceso por transporte (km) | Distancia en línea recta desde el centroide a la salida de autovía y al aeropuerto con vuelos regulares más cercanos | Simulador |
| Validación del ranking | Percentil mediano de los municipios con CPD reales y porcentaje en el 25 % superior; solo cuentan los CPD a 25 km o menos de un candidato | Ranking |
| Error de cada modelo | MAE, RMSE, MAPE y MASE del backtesting | Calidad de los modelos |
| CAPEX (M€) | Suma de edificio, conexión eléctrica, suelo y, si se piden, equipos TI y fotovoltaica (sección 4.12) | Mapa |
| OPEX anual (M€) | Energía con el precio previsto por Mario, agua, personal, mantenimiento y otros; con rango bajo-alto | Mapa |
| Coste total en la vida útil y CO₂ | CAPEX más la suma del OPEX de cada año; CO₂ con el factor nacional corregido por la cuota renovable de la comunidad | Mapa |
| Avisos de encaje | Conexión costosa, subestación de 400 kV lejana, riesgo hídrico y refuerzo sísmico | Mapa |

## 6.4 Estado

Implementado y fusionado en `desarrollo` (PR #15; transporte y zona de búsqueda, PR #18); la sección del mapa y la de costes se añaden en la integración del trabajo de Arnau Higueras, y el 04-12-2026 se rediseña como página única con estilo «Aurora» (decisión I12). Se ha probado sin navegador con `streamlit.testing.AppTest` (sin excepciones) y revisado en el navegador. Si faltan datos, el dashboard indica qué comando ejecutar (`python -m cpd descargar`).

La conectividad y el agua ya son dimensiones de la puntuación. El mapa carga el GeoJSON una sola vez y lo guarda en caché por combinación de colores, de modo que un clic no vuelve a construir los 8.000 polígonos. Pendiente: revisar el dashboard en el navegador con el clima descargado, porque hoy la dimensión de clima queda sin datos.
