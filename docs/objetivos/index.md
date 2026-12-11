# Objetivos y tecnologías

El enunciado fija diez objetivos específicos. Cada página de esta sección explica **cómo se ha resuelto** uno o varios de ellos, **con qué tecnología** y **por qué** se eligió esa y no otra.

| Nº | Objetivo del enunciado | Cómo se resuelve | Tecnología principal | Página |
|---|---|---|---|---|
| 1 | Identificar y recopilar fuentes de datos relevantes | 16 fuentes públicas descargadas automáticamente, con caché y reintentos | requests, APIs REST | [Fuentes, ETL y limpieza](datos.md#fuentes) |
| 2 | Diseñar procesos ETL para integrar datos heterogéneos | Un módulo por fuente con extracción, transformación y carga; todo se une por el código INE del municipio | pandas, GeoPandas | [Fuentes, ETL y limpieza](datos.md#etl) |
| 3 | Limpiar, transformar y validar los datos | Validación automática de cada tabla (duplicados, huecos, rangos) e informe de calidad | pandas, pytest | [Fuentes, ETL y limpieza](datos.md#calidad) |
| 4 | Diseñar un Data Lake y un Data Warehouse | Zonas bruta y refinada en ficheros; almacén en estrella en un único fichero | Parquet, DuckDB | [Data Lake y Data Warehouse](almacenamiento.md) |
| 5 | Realizar análisis exploratorio de datos | Demanda, precio, punta y temperatura; indicadores territoriales | matplotlib, pandas | [Análisis y correlaciones](analisis.md) |
| 6 | Detectar correlaciones entre variables territoriales y la viabilidad | Correlaciones de Spearman, contraste con los municipios que tienen CPD y SHAP | SciPy, SHAP | [Análisis y correlaciones](analisis.md#correlaciones) |
| 7 | Construir modelos predictivos con aprendizaje automático | Gradient boosting para la previsión a corto plazo; Random Forest para el parecido al mercado | scikit-learn | [Modelos y series temporales](modelos.md) |
| 8 | Diseñar un simulador capaz de evaluar escenarios | El usuario cambia el CPD, la zona, los requisitos y el escenario de precios y todo se recalcula | Python, Streamlit | [Simulador](simulador.md) |
| 9 | Crear dashboards interactivos para la toma de decisiones | Página única con mapa clicable, ficha, ranking y simulador, en tres idiomas | Streamlit, pydeck, Plotly | [Cuadro de mandos](dashboard.md) |
| 10 | Elaborar predicciones de evolución futura con series temporales | Demanda, punta y precio a 10 años con intervalos | statsmodels | [Modelos y series temporales](modelos.md#prevision) |

## Arquitectura { #arquitectura }

<!-- diagrama: arquitectura | Arquitectura de Emplaza -->
```mermaid
flowchart TB
    subgraph Fuentes[Fuentes públicas]
        direction LR
        REE[REE: demanda y precios]
        AEMET[AEMET: temperatura y clima]
        INE[INE y SEPE: municipios, población, renta, paro]
        TER[SETID, PeeringDB, OpenStreetMap, Copernicus, BOE, WRI, MIVAU]
    end
    subgraph Lake[Data Lake]
        RAW[data/raw<br/>respuestas originales]
        PROC[data/processed<br/>Parquet limpio y validado]
    end
    DW[(Data Warehouse<br/>DuckDB en estrella)]
    subgraph Modelos
        PREV[Previsión: consumo, punta y precio]
        NOTA[Nota de viabilidad]
        COST[Costes CAPEX y OPEX]
        VAL[Validación con CPD reales]
    end
    APP[Dashboard Streamlit]
    Fuentes -->|cpd.etl| RAW --> PROC -->|cpd.warehouse| DW
    DW --> NOTA & COST & VAL
    PROC --> PREV
    PREV -->|precio previsto| COST
    NOTA & COST & VAL & PREV --> APP
```

De arriba abajo: las fuentes públicas entran por los módulos `cpd.etl`, que guardan la respuesta original (`data/raw`) y una tabla limpia en Parquet (`data/processed`). `cpd.warehouse` las carga en el almacén DuckDB, del que leen la nota, los costes y la validación. La previsión eléctrica se entrena con las series limpias y pasa su precio previsto al modelo de costes. Los cuatro resultados llegan al dashboard.

Todo el código es un único paquete de Python, `cpd`, que se maneja desde una [línea de comandos](../manual/linea-comandos.md) (`python -m cpd …`) y un dashboard (`streamlit run app.py`).

## Tecnologías y por qué { #tecnologias }

| Capa | Tecnología | Por qué esta | Alternativas descartadas |
|---|---|---|---|
| Lenguaje | **Python 3.11-3.13** | Es el estándar en ciencia de datos y lo que se usa en el máster | — |
| Tablas | **pandas** y **PyArrow** | Manipulación en memoria y lectura y escritura de Parquet | Spark: el volumen (unos GB) cabe de sobra en un portátil |
| Geodatos | **GeoPandas**, Shapely, pyproj, rasterio | Contornos municipales, distancias y pendiente desde el modelo del terreno | Un SIG de escritorio: no sería reproducible desde código |
| Data Lake | **Parquet** en carpetas | Columnar, comprimido, conserva los tipos de dato y se lee por columnas | CSV: ocupa entre 5 y 10 veces más y pierde los tipos |
| Data Warehouse | **DuckDB** | Base de datos analítica en un único fichero, sin servidor, con SQL estándar y lectura directa de Parquet | PostgreSQL (necesita servidor) y un clúster Spark (sobredimensionado) |
| Aprendizaje automático | **scikit-learn** | Gradient boosting, Random Forest, regresión logística y validación cruzada con la misma interfaz | Redes neuronales: con pocos casos sobreajustan y no se explican |
| Series temporales | **statsmodels** | Holt-Winters y SARIMAX con intervalos de confianza | — |
| Explicabilidad | **SHAP** | Contribución de cada variable al clasificador, con su signo, exacta en modelos de árboles | — |
| Visualización | **matplotlib**, **Plotly** | Figuras estáticas para los informes e interactivas para el dashboard | — |
| Mapa | **pydeck** (deck.gl) | Dibuja los 8.132 polígonos con WebGL y devuelve el municipio al hacer clic ([experimento](../experimentos/dashboard.md#mapa)) | — |
| Dashboard | **Streamlit** | Interfaz web en Python, sin escribir JavaScript, rápida de iterar | Una web aparte con API: de 5 a 7 días más de trabajo ([experimento](../experimentos/dashboard.md#web-aparte)) |
| Calidad | **pytest**, **ruff**, **GitHub Actions** | Tests y estilo automáticos en cada cambio, en tres versiones de Python | — |
| Documentación | **MkDocs Material** | Esta web: Markdown versionado con el código, buscador y modo oscuro | El documento Word: no se puede navegar ni enlazar |
