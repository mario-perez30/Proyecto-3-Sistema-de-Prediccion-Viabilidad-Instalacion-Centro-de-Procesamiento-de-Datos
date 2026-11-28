# Almacenamiento

El proyecto guarda los datos en tres capas de un Data Lake de ficheros y, encima, en un Data Warehouse DuckDB con esquema en estrella. Las rutas salen de `rutas.py` y los parámetros de `config/`.

## Arquitectura del Data Lake

| Capa | Qué contiene | Formato | Quién la escribe |
|---|---|---|---|
| **bronze** (`data/bronze/`) | Datos tal como se descargan, sin transformar. Una carpeta por fuente. | Parquet para las tablas (`ree/precios_diarios.parquet`, `peeringdb/facilities.parquet`, `ine/*/…parquet`, `cobertura/…parquet`…), JSON de respuesta de la API (`ree/json/`, `osm/*.json`), GeoTIFF del MDT de Copernicus (`mdt/*.tif`), GeoJSON de municipios, y las fuentes originales en XLS, XLSX, ZIP y PDF. Cada carpeta tiene un `_meta.json` con la descarga. | Módulos de `ingesta/`, uno por fuente (`python -m p3_planificacion_cpd.ingesta.ree`, etc.) |
| **silver** (`data/silver/`) | Datos limpios, tipados y validados. Una fila por municipio en la tabla de indicadores. | Parquet; `geo/municipios.parquet` y `geo/indicadores_geo.parquet` (GeoParquet para la geometría), `geo/pendiente/` (teselas de pendiente), `indicadores.parquet` (municipio × indicador, con las columnas `*_imputado`) | `geo/` (`python -m p3_planificacion_cpd.geo.municipios`, `python -m p3_planificacion_cpd.geo.indicadores`) y `limpieza/` (`python -m p3_planificacion_cpd.limpieza`) |
| **gold** (`data/gold/`) | Salidas listas para el consumo final. | GeoJSON simplificado (`mapa_municipios.geojson`) para el mapa del dashboard | `geo/municipios` |
| **Almacén** (`data/almacen.duckdb`) | Esquema en estrella para consultar y cruzar tablas. Lee los Parquet de silver y bronze con `read_parquet`. | DuckDB | `almacen/` (`python -m p3_planificacion_cpd.almacen`) |

Los datos no están en git: `data/` se regenera con el pipeline. Los informes de calidad van a `reports/`.

## Esquema en estrella

```mermaid
erDiagram
    dim_ccaa ||--o{ dim_provincia : "cod_ccaa_ine"
    dim_ccaa ||--o{ dim_municipio : "cod_ccaa_ine"
    dim_provincia ||--o{ dim_municipio : "cod_provincia"
    dim_municipio ||--|| hecho_indicadores_municipio : "cod_ine"
    dim_municipio ||--o{ hecho_cpd_existente : "cod_ine"
    dim_tiempo ||--o{ hecho_precio_electrico_diario : "fecha"
    dim_tiempo ||--o{ hecho_demanda_diaria : "fecha"

    dim_ccaa {
        VARCHAR cod_ccaa_ine PK
        VARCHAR nombre
    }
    dim_provincia {
        VARCHAR cod_provincia PK
        VARCHAR provincia
        VARCHAR cod_ccaa_ine FK
    }
    dim_municipio {
        VARCHAR cod_ine PK
        VARCHAR nombre
        VARCHAR cod_provincia FK
        VARCHAR provincia
        VARCHAR cod_ccaa_ine FK
        DOUBLE superficie_km2
        DOUBLE lon
        DOUBLE lat
    }
    dim_tiempo {
        DATE fecha PK
        INTEGER anio
        INTEGER mes
        INTEGER dia
        INTEGER trimestre
        INTEGER dia_semana
    }
    hecho_indicadores_municipio {
        VARCHAR cod_ine PK
        DOUBLE pct_renovable
        DOUBLE dist_cpd_km
        BIGINT n_cpd_existentes
        BOOLEAN hay_cpd
    }
    hecho_precio_electrico_diario {
        DATE fecha PK
        VARCHAR tipo_precio PK
        DOUBLE precio_eur_mwh
        BIGINT intervalos
    }
    hecho_demanda_diaria {
        DATE fecha PK
        DOUBLE demanda_mwh
    }
    hecho_cpd_existente {
        BIGINT id PK
        VARCHAR nombre
        VARCHAR cod_ine FK
        DOUBLE lat
        DOUBLE lon
        VARCHAR organizacion
    }
```

El diagrama muestra las claves y algunas medidas. El listado completo de columnas está en la sección siguiente.

## Tablas

Las cifras son las de la última construcción de la base real.

| Tabla | Grano | Filas | Clave primaria | Claves foráneas |
|---|---|---|---|---|
| `dim_ccaa` | Comunidad o ciudad autónoma | 19 | `cod_ccaa_ine` | — |
| `dim_provincia` | Provincia | 52 | `cod_provincia` | `cod_ccaa_ine` → `dim_ccaa` |
| `dim_municipio` | Municipio | 8 131 | `cod_ine` | `cod_provincia` → `dim_provincia`; `cod_ccaa_ine` → `dim_ccaa` |
| `dim_tiempo` | Día | 4 715 | `fecha` | — |
| `hecho_indicadores_municipio` | Municipio | 8 131 | `cod_ine` | `cod_ine` → `dim_municipio` |
| `hecho_precio_electrico_diario` | Día y tipo de precio | 6 722 | `fecha`, `tipo_precio` | `fecha` → `dim_tiempo` |
| `hecho_demanda_diaria` | Día | 4 713 | `fecha` | `fecha` → `dim_tiempo` |
| `hecho_cpd_existente` | Instalación de PeeringDB | 72 | `id` | `cod_ine` → `dim_municipio` (nulo en 3 filas) |

### dim_ccaa

Las 19 comunidades y ciudades autónomas con su código INE (01 a 19). El nombre viene de `config/almacen.yaml`, porque las fuentes de bronze no traen el nombre oficial con ese código.

### dim_provincia

Las 52 provincias con su código INE, su nombre y la CCAA a la que pertenecen. La asignación provincia → CCAA es la de `config/limpieza.yaml`.

### dim_municipio

Un municipio por `cod_ine` de 5 dígitos, sin duplicados. Atributos: `nombre`, `cod_provincia`, `provincia`, `cod_ccaa_ine`, `superficie_km2`, y `lon`/`lat` del punto representativo (WGS84).

### dim_tiempo

Un día por fila entre la primera y la última fecha de las series de REE (del 1 de enero de 2014 al 28 de noviembre de 2026). Columnas: `anio`, `mes`, `dia`, `trimestre` y `dia_semana`, que sigue la norma ISO (1 = lunes, 7 = domingo).

### hecho_indicadores_municipio

Todas las columnas de `data/silver/indicadores.parquet` que no son atributos de municipio, con una fila por `cod_ine`. Las columnas se agrupan por dominio con comentarios en `esquema.sql`:

- **Energía:** `pct_renovable`.
- **Talento y salario:** `salario_medio_eur`, `salario_medio_imputado`, `pct_estudios_superiores`.
- **Suelo y precios:** `precio_suelo_urbano_eur_m2`, `precio_suelo_imputado`, `precio_agua_eur_m3`.
- **Conectividad:** `cobertura_ftth`, `cobertura_100mbps`, `cobertura_1gbps`.
- **Distancias (km):** `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km`, `dist_ixp_km`, `dist_autopista_km`, `dist_aeropuerto_km`, `dist_puerto_km`, `dist_cpd_km`.
- **CPD existentes:** `n_cpd_existentes`, `hay_cpd`.
- **Población y crecimiento:** `poblacion_50km`, `crecimiento_10a_pct`.
- **Terreno:** `pct_suelo_industrial`, `pct_terreno_llano`, `pendiente_media_pct`.
- **Estrés hídrico:** `estres_hidrico_score`, `estres_hidrico_cat`, `estres_hidrico_label`, `estres_hidrico_imputado`, `estres_hidrico_2050`.
- **Sismicidad:** `sismicidad_listado`, `sismicidad_ab_g`.
- **Clima:** `estacion_aemet_cod`, `dist_estacion_km`, `temp_media_anual`, `temp_max_abs`, `dias_calor`. Están vacías (NULL) mientras falte la fuente AEMET.

Las marcas `*_imputado` indican que el valor viene de una imputación por vecindad o por media, no de un dato directo.

### hecho_precio_electrico_diario

Precio diario por tipo (`PVPC` o `Precio mercado spot`) desde `ree/precios_diarios.parquet`. `precio_eur_mwh` es la media de los `intervalos` del día, que calcula la ingesta. La clave primaria es el par `(fecha, tipo_precio)`.

### hecho_demanda_diaria

Demanda eléctrica diaria (`demanda_mwh`) desde `ree/demanda_diaria.parquet`.

### hecho_cpd_existente

Instalaciones de PeeringDB con su municipio. La asignación se hace por punto en polígono (`almacen/cpd.py`), con la misma regla que `geo/indicadores.py`: si un punto cae en el límite de dos municipios, gana el primero. Las instalaciones sin coordenadas o en el mar quedan con `cod_ine` nulo. El recuento por municipio se comprueba contra `n_cpd_existentes` de la capa silver; si no coincide, la construcción falla.

## Consultas de ejemplo

`src/p3_planificacion_cpd/almacen/consultas.py` contiene funciones reutilizables que abren la base en solo lectura:

- `top_municipios(con, indicador, n)`: ranking de municipios por un indicador.
- `indicadores_medios_por_ccaa(con, indicadores)`: media municipal por CCAA.
- `precio_medio_anual(con, tipo_precio)`: precio eléctrico medio por año y tipo.
- `municipios_con_cpd(con, indicadores)`: municipios con CPD existentes y sus indicadores.

Los nombres de indicador se validan contra las columnas del hecho antes de usarse en la consulta.

## Cómo reconstruir la base

La base se genera desde las capas silver y bronze, así que hay que tener el pipeline al día. El orden es:

```bash
uv sync --all-groups
uv run python -m p3_planificacion_cpd.ingesta.ree           # y el resto de fuentes de ingesta/
uv run python -m p3_planificacion_cpd.geo.municipios
uv run python -m p3_planificacion_cpd.geo.indicadores
uv run python -m p3_planificacion_cpd.limpieza
uv run python -m p3_planificacion_cpd.almacen
```

El último comando borra `data/almacen.duckdb` y lo vuelve a crear desde cero. La base se escribe primero en `data/almacen.tmp.duckdb` y solo reemplaza a la anterior si la carga y las comprobaciones terminan bien. Si algo falla, la base anterior se conserva.

Para comprobar la base después de construirla:

```bash
uv run python -c "from p3_planificacion_cpd.almacen.consultas import abrir_almacen; from p3_planificacion_cpd.almacen.cargar import contar_huerfanos; print(contar_huerfanos(abrir_almacen()))"
```

Todos los valores deben ser 0. Los tests en `tests/almacen/` construyen una base pequeña con datos sintéticos, así que no necesitan el pipeline completo:

```bash
uv run pytest -q tests/almacen
```

Las decisiones de diseño del almacén (asignación de CPD, dimensión de tiempo, nombres de CCAA y orden de carga) están en la [bitácora de decisiones](bitacora.md).
