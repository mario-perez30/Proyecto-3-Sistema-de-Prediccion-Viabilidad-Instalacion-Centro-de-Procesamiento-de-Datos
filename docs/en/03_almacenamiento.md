> 🌐 [Castellano](../03_almacenamiento.md) · **English** · [Català](../ca/03_almacenamiento.md)

# 3. Data management and storage system

## 3.1 Overview

Storage follows a **Data Lake + Data Warehouse** architecture:

```
 Fuentes ──ETL──► data/raw/  ──limpieza y validación──► data/processed/ ──carga──► data/warehouse/cpd.duckdb
                  (bruto)                               (refinado)                 (modelo en estrella)
                  └────────────── Data Lake ──────────────────┘                    Data Warehouse
```

| Layer | Location | Format | Content | Written by |
|---|---|---|---|---|
| Raw zone | `data/raw/` | JSON, CSV, XLSX, GeoJSON as is | Original responses from each source. They are never modified: they allow reprocessing without downloading again and auditing the origin of each datum. | Extraction clients (`cpd.etl`) |
| Refined zone | `data/processed/` | Parquet | One clean table per dataset: correct types, normalised dates, no duplicates, validated. | Transformation processes (`cpd.etl.*`) |
| Data Warehouse | `data/warehouse/cpd.duckdb` | DuckDB | Star schema for analysis, models and the dashboard. | `cpd.warehouse.construir()` |
| Models | `models/<objetivo>/` | joblib, JSON, CSV | Trained models, metrics and forecasts. | `cpd.models.*` |

The raw zone and the warehouse are not uploaded to the repository (`.gitignore`): they are regenerated with the commands in the [installation manual](07_manual_instalacion.md) or the user manual on the documentation website. The refined zone is uploaded (about 14 MB of public data) so that the dashboard works right after cloning (decision I29). This keeps the repository light and always reproducible.

## 3.2 Why these technologies

- **Parquet** (refined zone): compressed columnar format. It takes 5 to 10 times less space than CSV, preserves data types (time-zone-aware dates, decimals) and allows reading only the columns needed.
- **DuckDB** (Data Warehouse): analytical (OLAP) database in a single file, with no server. It runs standard SQL with a vectorised engine, so an aggregation over more than 100,000 hourly rows takes milliseconds. It reads Parquet and pandas DataFrames directly and works the same on Windows, Linux and CI. For a data volume like that of the project (GB, not TB) it is more suitable than a PostgreSQL server or a Spark cluster, and the architecture allows migrating to them if the volume grew.

## 3.3 Star schema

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

### Dimensions

| Table | Grain | Main columns |
|---|---|---|
| `dim_fecha` | One day | `fecha_id` (YYYYMMDD), `fecha`, `anio`, `trimestre`, `mes`, `dia`, `dia_semana` (0 = Monday), `nombre_dia`, `fin_de_semana`, `festivo`, `nombre_festivo` |
| `dim_territorio` | One territory | `territorio_id`, `codigo` (ES, AN, CT…), `nombre`, `nivel` (`nacional`, `ccaa`, `provincia`, `municipio`) |

`dim_territorio` holds Spain, the 19 communities and the 52 provinces (72 rows). The communities come from the REE demand and from the municipalities, so that Melilla is included even though REE does not publish its demand. It also admits the `municipio` level, although municipalities have their own dimension (`dim_municipio`).

### Facts

| Table | Grain | Measures |
|---|---|---|
| `fact_demanda_diaria` | Day × territory | `demanda_mwh` |
| `fact_demanda_mensual` | Month × autonomous community | `demanda_mwh` |
| `fact_precio_horario` | Hour (UTC) | `precio_spot_eur_mwh`, `pvpc_eur_mwh` |
| `fact_temperatura_diaria` | Day × territory (weighted national and the station of each community) | `tmed`, `tmax`, `tmin`, `grados_dia_frio`, `grados_dia_calor` |
| `dim_municipio` | Municipality (INE code) | Name; denormalised hierarchy (`cpro`, `provincia`, `codigo_ccaa`, `ccaa`) and keys `provincia_id` and `ccaa_id` → `dim_territorio`; population, growth, area, density and coordinates |
| `fact_clima_municipio` | Municipality | Nearest AEMET station and its distance, mean temperature, summer maximum, days ≥ 35 °C, cooling degree days and absolute maximum; mean humidity, mean wind and maximum gust from the nearest station that measures them (I19) |
| `fact_transporte_municipio` | Municipality | Distance to the nearest dual-carriageway exit; nearest airport with scheduled flights (IATA code and name) and its distance |
| `fact_demanda_horaria` | Hour (UTC), peninsular system, since 2019 | `demanda_mw` (hourly mean), `demanda_max_mw` (5-minute peak), `demanda_prevista_ree_mw` |

### Views

| View | Use |
|---|---|
| `vw_precio_diario` | Mean, minimum and maximum price of each day with calendar attributes |
| `vw_demanda_mensual_nacional` | National demand aggregated by month |
| `vw_punta_diaria` | Peak, peak hour, trough, mean and number of hours with data for each day (`horas` < 23 = incomplete day in the source) |
| `vw_indicadores_municipio` | One row per municipality with all its indicators (the per-municipality facts, the data of its community and province and the latest water price). It is what the score, the costs, the validation and the dashboard read (`cpd.territorio.cargar_indicadores`, decision I18) |

### Integrity constraints

Primary keys on all tables, foreign keys from the facts to the dimensions, `NOT NULL` on mandatory measures and `CHECK` on the territorial level. Loading is **idempotent**: the file is recreated from scratch on each run, so repeating it never duplicates data.

## 3.4 ETL processes

| Step | What it does | Where |
|---|---|---|
| Extraction | Splits the period, queries the API with retries, saves the original JSON | `REEClient.serie()` |
| Transformation | Converts to a long table, converts dates to UTC and local time, aggregates quarter-hours to hours, pivots series, removes duplicates | `electricidad.demanda_diaria()`, `normalizar_precios()`… |
| Validation | Duplicates, calendar gaps, nulls and admissible ranges per column | `electricidad.validar()` |
| Load (lake) | Writes Parquet to `data/processed` and a JSON report | `electricidad.ejecutar()` |
| Load (warehouse) | Builds dimensions and facts in DuckDB | `warehouse.construir()` |

Validation ranges: daily demand between 200,000 and 1,200,000 MWh; prices between -500 and 3,000 €/MWh (technical limits of the harmonised European market).

## 3.5 Example queries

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

## 3.6 Backups and maintenance

- The raw zone is the local source of truth: copying it is enough to rebuild everything else offline.
- If the raw zone is lost, it is downloaded again with `python -m cpd descargar`.
- Recommended update: run `descargar`, `warehouse` and `entrenar` once a week (it can be scheduled with the Windows Task Scheduler or with `cron`).

## 3.7 Territorial indicators (integration of Arnau Higueras's module)

The ETLs in `cpd.etl` (connectivity, infrastructure, relief, seismicity, water, renewables and socioeconomics) write one Parquet table per source in `data/processed/`, with the same `codigo_ine` key as `municipios.parquet` and one row for each of its 8,132 municipalities (without a row, the value is null and, if imputed, there is a `<x>_imputado` column). Data by community (`codigo_ccaa`) and province (`cpro`) have their own table.

```mermaid
flowchart LR
    A[data/raw] --> B[cpd.etl.*]
    B --> C[data/processed/*.parquet]
    C --> D[cpd.territorio.cargar_indicadores]
    C --> E[cpd.warehouse.construir]
    D --> F[viabilidad, costes, validacion, dashboard]
    E --> G[(cpd.duckdb)]
```

`cpd.territorio.cargar_indicadores()` joins all the tables into one by `codigo_ine`. It is the only input of the score, the costs, the validation and the dashboard, so all four see the same data. If a table has not been generated yet, it is skipped with a warning and its criteria remain pending.

### New tables in `data/processed/`

| File | Key | Columns |
|---|---|---|
| `conectividad_municipios.parquet` | `codigo_ine` | `cobertura_ftth`, `cobertura_100mbps`, `cobertura_1gbps`, `anio_cobertura`, `dist_ixp_km`, `ixp_cercano` |
| `infraestructura_municipios.parquet` | `codigo_ine` | `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km`, `dist_puerto_km`, `pct_suelo_industrial` |
| `relieve_municipios.parquet` | `codigo_ine` | `pendiente_media_pct`, `pct_terreno_llano` |
| `sismicidad_municipios.parquet` | `codigo_ine` | `sismicidad_ab_g`, `sismicidad_listado` |
| `agua_municipios.parquet` | `codigo_ine` | `estres_hidrico_score`, `estres_hidrico_2050`, `estres_hidrico_cat`, `estres_hidrico_imputado`, `estres_hidrico_ratio`, `estres_hidrico_indice`, `estres_hidrico_2050_ratio`, `estres_hidrico_2050_indice`, `riesgo_sequia`, `variabilidad_interanual`, `variabilidad_estacional` |
| `renovables_ccaa.parquet` | `codigo_ccaa` | `anio`, `pct_renovable` (fraction 0-1) |
| `socioeconomia_ccaa.parquet` | `codigo_ccaa` | `salario_medio_eur`, `salario_medio_imputado`, `pct_estudios_superiores` |
| `precio_suelo_provincia.parquet` | `cpro` | `provincia`, `precio_suelo_urbano_eur_m2`, `precio_suelo_imputado` |
| `precio_agua.parquet` | `anio` | `precio_agua_eur_m3` (national) |
| `mapa_municipios.geojson` | `codigo_ine` | Simplified polygons for the map |

### New facts in the warehouse

| Table | Grain | Measures | Rows |
|---|---|---|---|
| `fact_conectividad_municipio` | Municipality | FTTH, 100 Mbps and 1 Gbps coverage, year, distance to the IXP and name of the IXP | 8,132 |
| `fact_infraestructura_municipio` | Municipality | Distance to 220 and 400 kV substations and to the port; % of industrial land | 8,132 |
| `fact_relieve_municipio` | Municipality | Mean slope and % of flat terrain | 8,132 |
| `fact_sismicidad_municipio` | Municipality | Basic seismic acceleration and whether it appears in Annex 1 | 8,132 |
| `fact_agua_municipio` | Municipality | Current and 2050 water stress, category and imputation flag; withdrawals/resource ratio and uncapped stress index (current and 2050); drought risk, interannual and seasonal variability | 8,132 |
| `fact_demografia_municipio` | Municipality | Mean age, % under 18 and aged 65 or over, net income per person (INE, ADRH), mean registered unemployment and its % over the population aged 18 to 64 (SEPE) | 8,132 |
| `fact_inundacion_municipio` | Municipality | % of the area inside the 100-year flood extent (SNCZI); only if the extents have been downloaded by hand (2.15) | 0 until downloaded |
| `fact_renovables_ccaa` | Year × community | `pct_renovable` | 19 |
| `fact_socioeconomia_ccaa` | Community | Average salary (and whether it is imputed) and % of population with higher education | 19 |
| `fact_suelo_provincia` | Province | Urban land price (€/m²) and whether it is imputed | 52 |
| `fact_precio_agua` | Year | Water price (€/m³, INE) | 1 |
| `dim_cpd_existente` | Real data centre | Source (PeeringDB or OpenStreetMap), name, operator and coordinates | 145 |

The first five have `codigo_ine` as primary key with a foreign key to `dim_municipio`; the community and province tables point to `dim_territorio`. Since decision I18 every table in `data/processed` used by the score and the costs is loaded, and the `vw_indicadores_municipio` view joins them.

Loading remains idempotent and tables missing from `data/processed` are skipped.

```python
from cpd.warehouse import consultar

# Municipios con mejor cobertura de 1 Gbps y cerca de un punto neutro
consultar("""
    SELECT m.nombre, c.cobertura_1gbps, c.dist_ixp_km, c.ixp_cercano
    FROM fact_conectividad_municipio c JOIN dim_municipio m USING (codigo_ine)
    WHERE c.cobertura_1gbps >= 0.99 ORDER BY c.dist_ixp_km LIMIT 10
""")
```

### New model outputs

| Folder | Content | Generated with |
|---|---|---|
| `models/costes/` | `costes_<preset>.csv` (one row per municipality) and `resumen.json` | `python -m cpd costes` |
| `models/validacion/` | `metricas.json` from the validation with real data centres and `probabilidad_municipios.csv` (similarity to the market of each municipality, decision I17) | `python -m cpd validar` |
