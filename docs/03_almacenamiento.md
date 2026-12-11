> 🌐 **Castellano** · [English](en/03_almacenamiento.md) · [Català](ca/03_almacenamiento.md)

# 3. Sistema de gestión y almacenamiento de datos

## 3.1 Visión general

El almacenamiento sigue una arquitectura de **Data Lake + Data Warehouse**:

```
 Fuentes ──ETL──► data/raw/  ──limpieza y validación──► data/processed/ ──carga──► data/warehouse/cpd.duckdb
                  (bruto)                               (refinado)                 (modelo en estrella)
                  └────────────── Data Lake ──────────────────┘                    Data Warehouse
```

| Capa | Ubicación | Formato | Contenido | Quién escribe |
|---|---|---|---|---|
| Zona bruta | `data/raw/` | JSON, CSV, XLSX, GeoJSON tal cual | Respuestas originales de cada fuente. Nunca se modifican: permiten reprocesar sin volver a descargar y auditar el origen de cada dato. | Clientes de extracción (`cpd.etl`) |
| Zona refinada | `data/processed/` | Parquet | Una tabla limpia por conjunto de datos: tipos correctos, fechas normalizadas, sin duplicados, validada. | Procesos de transformación (`cpd.etl.*`) |
| Data Warehouse | `data/warehouse/cpd.duckdb` | DuckDB | Modelo en estrella para análisis, modelos y dashboard. | `cpd.warehouse.construir()` |
| Modelos | `models/<objetivo>/` | joblib, JSON, CSV | Modelos entrenados, métricas y previsiones. | `cpd.models.*` |

La zona bruta y el almacén no se suben al repositorio (`.gitignore`): se regeneran con los comandos del [manual de uso](manual/datos.md). La zona refinada sí se sube (unos 14 MB de datos públicos), para que el dashboard funcione nada más clonar (decisión I29). Así el repositorio es ligero y siempre reproducible.

## 3.2 Por qué estas tecnologías

- **Parquet** (zona refinada): formato columnar comprimido. Ocupa entre 5 y 10 veces menos que CSV, conserva los tipos de dato (fechas con zona horaria, decimales) y permite leer solo las columnas necesarias.
- **DuckDB** (Data Warehouse): base de datos analítica (OLAP) en un único fichero, sin servidor. Ejecuta SQL estándar con motor vectorizado, de modo que una agregación sobre más de 100.000 filas horarias tarda milisegundos. Lee Parquet y DataFrames de pandas directamente y funciona igual en Windows, Linux y la CI. Para un volumen de datos como el del proyecto (GB, no TB) es más adecuada que un servidor PostgreSQL o un clúster Spark, y la arquitectura permite migrar a ellos si el volumen creciera.

## 3.3 Modelo en estrella

```
                         ┌──────────────────┐
                         │    dim_fecha     │
                         │ fecha_id (PK)    │
                         │ fecha, anio, mes │
                         │ dia_semana       │
                         │ festivo, ...     │
                         └────────┬─────────┘
                                  │
 ┌──────────────────┐   ┌─────────┴───────────┐   ┌──────────────────────┐
 │  dim_territorio  │   │ fact_demanda_diaria │   │ fact_precio_horario  │
 │ territorio_id PK ├───┤ fecha_id  (FK)      │   │ fecha_hora_utc (PK)  │
 │ codigo, nombre   │   │ territorio_id (FK)  │   │ fecha_id (FK)        │
 │ nivel            │   │ demanda_mwh         │   │ hora                 │
 └────────┬─────────┘   └─────────────────────┘   │ precio_spot_eur_mwh  │
          │             ┌─────────────────────┐   │ pvpc_eur_mwh         │
          └─────────────┤ fact_demanda_mensual│   └──────────────────────┘
                        │ fecha_id, territorio│
                        │ demanda_mwh         │
                        └─────────────────────┘
```

### Dimensiones

| Tabla | Grano | Columnas principales |
|---|---|---|
| `dim_fecha` | Un día | `fecha_id` (AAAAMMDD), `fecha`, `anio`, `trimestre`, `mes`, `dia`, `dia_semana` (0 = lunes), `nombre_dia`, `fin_de_semana`, `festivo`, `nombre_festivo` |
| `dim_territorio` | Un territorio | `territorio_id`, `codigo` (ES, AN, CT…), `nombre`, `nivel` (`nacional`, `ccaa`, `provincia`, `municipio`) |

`dim_territorio` tiene España, las 19 comunidades y las 52 provincias (72 filas). Las comunidades salen de la demanda de REE y de los municipios, para que Melilla esté aunque REE no publique su demanda. Admite también el nivel `municipio`, aunque los municipios tienen su propia dimensión (`dim_municipio`).

### Hechos

| Tabla | Grano | Medidas |
|---|---|---|
| `fact_demanda_diaria` | Día × territorio | `demanda_mwh` |
| `fact_demanda_mensual` | Mes × comunidad autónoma | `demanda_mwh` |
| `fact_precio_horario` | Hora (UTC) | `precio_spot_eur_mwh`, `pvpc_eur_mwh` |
| `fact_temperatura_diaria` | Día × territorio (nacional ponderada y estación de cada comunidad) | `tmed`, `tmax`, `tmin`, `grados_dia_frio`, `grados_dia_calor` |
| `dim_municipio` | Municipio (código INE) | Nombre; jerarquía desnormalizada (`cpro`, `provincia`, `codigo_ccaa`, `ccaa`) y claves `provincia_id` y `ccaa_id` → `dim_territorio`; población, crecimiento, superficie, densidad y coordenadas |
| `fact_clima_municipio` | Municipio | Estación de AEMET más cercana y su distancia, temperatura media, máxima de verano, días ≥ 35 °C, grados-día de refrigeración y máxima absoluta; humedad media, viento medio y racha máxima de la estación más cercana que los mide (I19) |
| `fact_transporte_municipio` | Municipio | Distancia a la salida de autovía más cercana; aeropuerto con vuelos regulares más cercano (código IATA y nombre) y su distancia |
| `fact_demanda_horaria` | Hora (UTC), sistema peninsular, desde 2019 | `demanda_mw` (media de la hora), `demanda_max_mw` (punta de 5 minutos), `demanda_prevista_ree_mw` |

### Vistas

| Vista | Uso |
|---|---|
| `vw_precio_diario` | Precio medio, mínimo y máximo de cada día con atributos de calendario |
| `vw_demanda_mensual_nacional` | Demanda nacional agregada por mes |
| `vw_punta_diaria` | Punta, hora punta, valle, media y nº de horas con dato de cada día (`horas` < 23 = día incompleto en la fuente) |
| `vw_indicadores_municipio` | Una fila por municipio con todos sus indicadores (los hechos por municipio, los datos de su comunidad y su provincia y el último precio del agua). Es lo que leen la puntuación, los costes, la validación y el dashboard (`cpd.territorio.cargar_indicadores`, decisión I18) |

### Restricciones de integridad

Claves primarias en todas las tablas, claves foráneas de los hechos a las dimensiones, `NOT NULL` en las medidas obligatorias y `CHECK` sobre el nivel territorial. La carga es **idempotente**: el fichero se recrea desde cero en cada ejecución, de modo que repetirla nunca duplica datos.

## 3.4 Procesos ETL

| Paso | Qué hace | Dónde |
|---|---|---|
| Extracción | Trocea el periodo, consulta la API con reintentos, guarda el JSON original | `REEClient.serie()` |
| Transformación | Convierte a tabla larga, pasa fechas a UTC y a hora local, agrega cuartos de hora a horas, pivota series, elimina duplicados | `electricidad.demanda_diaria()`, `normalizar_precios()`… |
| Validación | Duplicados, huecos de calendario, nulos y rangos admisibles por columna | `electricidad.validar()` |
| Carga (lago) | Escribe Parquet en `data/processed` e informe JSON | `electricidad.ejecutar()` |
| Carga (almacén) | Construye dimensiones y hechos en DuckDB | `warehouse.construir()` |

Rangos de validación: demanda diaria entre 200.000 y 1.200.000 MWh; precios entre -500 y 3.000 €/MWh (límites técnicos del mercado europeo armonizado).

## 3.5 Consultas de ejemplo

```python
from cpd.warehouse import consultar

# Precio medio anual
consultar("SELECT anio, round(avg(precio_spot_medio), 2) AS precio FROM vw_precio_diario GROUP BY anio ORDER BY anio")

# Demanda media por día de la semana
consultar("""
    SELECT f.nombre_dia, avg(d.demanda_mwh) AS demanda_media
    FROM fact_demanda_diaria d JOIN dim_fecha f USING (fecha_id)
    GROUP BY f.dia_semana, f.nombre_dia ORDER BY f.dia_semana
""")
```

## 3.6 Copias de seguridad y mantenimiento

- La zona bruta es la fuente de verdad local: basta con copiarla para reconstruir todo lo demás sin conexión.
- Si la zona bruta se pierde, se vuelve a descargar con `python -m cpd descargar`.
- Actualización recomendada: ejecutar `descargar`, `warehouse` y `entrenar` una vez por semana (se puede programar con el Programador de tareas de Windows o con `cron`).

## 3.7 Indicadores territoriales (integración del módulo de Arnau Higueras)

Los ETL de `cpd.etl` (conectividad, infraestructura, relieve, sismicidad, agua, renovables y socioeconomía) escriben una tabla Parquet por fuente en `data/processed/`, con la misma clave `codigo_ine` que `municipios.parquet` y una fila por cada uno de sus 8.132 municipios (sin fila, el dato es nulo y, si se imputa, hay una columna `<x>_imputado`). Los datos por comunidad (`codigo_ccaa`) y provincia (`cpro`) tienen su propia tabla.

<!-- diagrama: inf-flujo-indicadores | De los ficheros brutos a la tabla de indicadores -->
```mermaid
flowchart LR
    A[data/raw] --> B[cpd.etl.*]
    B --> C[data/processed/*.parquet]
    C --> D[cpd.territorio.cargar_indicadores]
    C --> E[cpd.warehouse.construir]
    D --> F[viabilidad, costes, validacion, dashboard]
    E --> G[(cpd.duckdb)]
```

`cpd.territorio.cargar_indicadores()` une todas las tablas en una sola por `codigo_ine`. Es la única entrada de la puntuación, los costes, la validación y el dashboard, de modo que los cuatro ven los mismos datos. Si una tabla aún no se ha generado, se omite con un aviso y sus criterios quedan pendientes.

### Tablas nuevas en `data/processed/`

| Fichero | Clave | Columnas |
|---|---|---|
| `conectividad_municipios.parquet` | `codigo_ine` | `cobertura_ftth`, `cobertura_100mbps`, `cobertura_1gbps`, `anio_cobertura`, `dist_ixp_km`, `ixp_cercano` |
| `infraestructura_municipios.parquet` | `codigo_ine` | `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km`, `dist_puerto_km`, `pct_suelo_industrial` |
| `relieve_municipios.parquet` | `codigo_ine` | `pendiente_media_pct`, `pct_terreno_llano` |
| `sismicidad_municipios.parquet` | `codigo_ine` | `sismicidad_ab_g`, `sismicidad_listado` |
| `agua_municipios.parquet` | `codigo_ine` | `estres_hidrico_score`, `estres_hidrico_2050`, `estres_hidrico_cat`, `estres_hidrico_imputado`, `estres_hidrico_ratio`, `estres_hidrico_indice`, `estres_hidrico_2050_ratio`, `estres_hidrico_2050_indice`, `riesgo_sequia`, `variabilidad_interanual`, `variabilidad_estacional` |
| `renovables_ccaa.parquet` | `codigo_ccaa` | `anio`, `pct_renovable` (fracción 0-1) |
| `socioeconomia_ccaa.parquet` | `codigo_ccaa` | `salario_medio_eur`, `salario_medio_imputado`, `pct_estudios_superiores` |
| `precio_suelo_provincia.parquet` | `cpro` | `provincia`, `precio_suelo_urbano_eur_m2`, `precio_suelo_imputado` |
| `precio_agua.parquet` | `anio` | `precio_agua_eur_m3` (nacional) |
| `mapa_municipios.geojson` | `codigo_ine` | Polígonos simplificados para el mapa |

### Hechos nuevos en el almacén

| Tabla | Grano | Medidas | Filas |
|---|---|---|---|
| `fact_conectividad_municipio` | Municipio | Coberturas FTTH, 100 Mbps y 1 Gbps, año, distancia al IXP y nombre del IXP | 8.132 |
| `fact_infraestructura_municipio` | Municipio | Distancia a subestaciones de 220 y 400 kV y al puerto; % de suelo industrial | 8.132 |
| `fact_relieve_municipio` | Municipio | Pendiente media y % de terreno llano | 8.132 |
| `fact_sismicidad_municipio` | Municipio | Aceleración sísmica básica y si figura en el anejo 1 | 8.132 |
| `fact_agua_municipio` | Municipio | Estrés hídrico actual, a 2050, categoría y marca de imputación; ratio extracciones/recurso e índice de estrés sin tope (actual y 2050); riesgo de sequía, variabilidad interanual y estacional | 8.132 |
| `fact_demografia_municipio` | Municipio | Edad media, % de menores de 18 y de 65 o más, renta neta por persona (INE, ADRH), paro registrado medio y su % sobre la población de 18 a 64 (SEPE) | 8.132 |
| `fact_inundacion_municipio` | Municipio | % de la superficie en la lámina de inundación de 100 años (SNCZI); solo si se han descargado las láminas a mano (2.15) | 0 hasta la descarga |
| `fact_renovables_ccaa` | Año × comunidad | `pct_renovable` | 19 |
| `fact_socioeconomia_ccaa` | Comunidad | Salario medio (y si está imputado) y % de población con estudios superiores | 19 |
| `fact_suelo_provincia` | Provincia | Precio del suelo urbano (€/m²) y si está imputado | 52 |
| `fact_precio_agua` | Año | Precio del agua (€/m³, INE) | 1 |
| `dim_cpd_existente` | CPD real | Fuente (PeeringDB u OpenStreetMap), nombre, operador y coordenadas | 145 |

Las cinco primeras tienen como clave primaria `codigo_ine` con clave foránea a `dim_municipio`; las de comunidad y provincia apuntan a `dim_territorio`. Desde la decisión I18 se cargan todas las tablas de `data/processed` que usan la puntuación y los costes, y la vista `vw_indicadores_municipio` las une.

La carga sigue siendo idempotente y las tablas que falten en `data/processed` se omiten.

```python
from cpd.warehouse import consultar

# Municipios con mejor cobertura de 1 Gbps y cerca de un punto neutro
consultar("""
    SELECT m.nombre, c.cobertura_1gbps, c.dist_ixp_km, c.ixp_cercano
    FROM fact_conectividad_municipio c JOIN dim_municipio m USING (codigo_ine)
    WHERE c.cobertura_1gbps >= 0.99 ORDER BY c.dist_ixp_km LIMIT 10
""")
```

### Salidas de modelos nuevas

| Carpeta | Contenido | Se genera con |
|---|---|---|
| `models/costes/` | `costes_<preset>.csv` (una fila por municipio) y `resumen.json` | `python -m cpd costes` |
| `models/validacion/` | `metricas.json` de la validación con CPD reales y `probabilidad_municipios.csv` (parecido al mercado de cada municipio, decisión I17) | `python -m cpd validar` |

