> 🌐 [Castellano](../03_almacenamiento.md) · [English](../en/03_almacenamiento.md) · **Català**

# 3. Sistema de gestió i emmagatzematge de dades

## 3.1 Visió general

L'emmagatzematge segueix una arquitectura de **Data Lake + Data Warehouse**:

```
 Fuentes ──ETL──► data/raw/  ──limpieza y validación──► data/processed/ ──carga──► data/warehouse/cpd.duckdb
                  (bruto)                               (refinado)                 (modelo en estrella)
                  └────────────── Data Lake ──────────────────┘                    Data Warehouse
```

| Capa | Ubicació | Format | Contingut | Qui escriu |
|---|---|---|---|---|
| Zona bruta | `data/raw/` | JSON, CSV, XLSX, GeoJSON tal qual | Respostes originals de cada font. Mai es modifiquen: permeten reprocessar sense tornar a descarregar i auditar l'origen de cada dada. | Clients d'extracció (`cpd.etl`) |
| Zona refinada | `data/processed/` | Parquet | Una taula neta per conjunt de dades: tipus correctes, dates normalitzades, sense duplicats, validada. | Processos de transformació (`cpd.etl.*`) |
| Data Warehouse | `data/warehouse/cpd.duckdb` | DuckDB | Model en estrella per a anàlisi, models i dashboard. | `cpd.warehouse.construir()` |
| Models | `models/<objetivo>/` | joblib, JSON, CSV | Models entrenats, mètriques i previsions. | `cpd.models.*` |

La zona bruta i el magatzem no es pugen al repositori (`.gitignore`): es regeneren amb les ordres del [manual d'instal·lació](07_manual_instalacion.md) o del manual d'ús de la web de documentació. La zona refinada sí que es puja (uns 14 MB de dades públiques), perquè el dashboard funcioni tot just clonar (decisió I29). Així el repositori és lleuger i sempre reproduïble.

## 3.2 Per què aquestes tecnologies

- **Parquet** (zona refinada): format columnar comprimit. Ocupa entre 5 i 10 vegades menys que CSV, conserva els tipus de dada (dates amb zona horària, decimals) i permet llegir només les columnes necessàries.
- **DuckDB** (Data Warehouse): base de dades analítica (OLAP) en un únic fitxer, sense servidor. Executa SQL estàndard amb motor vectoritzat, de manera que una agregació sobre més de 100.000 files horàries triga mil·lisegons. Llegeix Parquet i DataFrames de pandas directament i funciona igual a Windows, Linux i la CI. Per a un volum de dades com el del projecte (GB, no TB) és més adequada que un servidor PostgreSQL o un clúster Spark, i l'arquitectura permet migrar-hi si el volum creixés.

## 3.3 Model en estrella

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

| Taula | Gra | Columnes principals |
|---|---|---|
| `dim_fecha` | Un dia | `fecha_id` (AAAAMMDD), `fecha`, `anio`, `trimestre`, `mes`, `dia`, `dia_semana` (0 = dilluns), `nombre_dia`, `fin_de_semana`, `festivo`, `nombre_festivo` |
| `dim_territorio` | Un territori | `territorio_id`, `codigo` (ES, AN, CT…), `nombre`, `nivel` (`nacional`, `ccaa`, `provincia`, `municipio`) |

`dim_territorio` té Espanya, les 19 comunitats i les 52 províncies (72 files). Les comunitats surten de la demanda de REE i dels municipis, perquè Melilla hi sigui encara que REE no en publiqui la demanda. Admet també el nivell `municipio`, tot i que els municipis tenen la seva pròpia dimensió (`dim_municipio`).

### Fets

| Taula | Gra | Mesures |
|---|---|---|
| `fact_demanda_diaria` | Dia × territori | `demanda_mwh` |
| `fact_demanda_mensual` | Mes × comunitat autònoma | `demanda_mwh` |
| `fact_precio_horario` | Hora (UTC) | `precio_spot_eur_mwh`, `pvpc_eur_mwh` |
| `fact_temperatura_diaria` | Dia × territori (nacional ponderada i estació de cada comunitat) | `tmed`, `tmax`, `tmin`, `grados_dia_frio`, `grados_dia_calor` |
| `dim_municipio` | Municipi (codi INE) | Nom; jerarquia desnormalitzada (`cpro`, `provincia`, `codigo_ccaa`, `ccaa`) i claus `provincia_id` i `ccaa_id` → `dim_territorio`; població, creixement, superfície, densitat i coordenades |
| `fact_clima_municipio` | Municipi | Estació d'AEMET més propera i la seva distància, temperatura mitjana, màxima d'estiu, dies ≥ 35 °C, graus-dia de refrigeració i màxima absoluta; humitat mitjana, vent mitjà i ratxa màxima de l'estació més propera que els mesura (I19) |
| `fact_transporte_municipio` | Municipi | Distància a la sortida d'autovia més propera; aeroport amb vols regulars més proper (codi IATA i nom) i la seva distància |
| `fact_demanda_horaria` | Hora (UTC), sistema peninsular, des de 2019 | `demanda_mw` (mitjana de l'hora), `demanda_max_mw` (punta de 5 minuts), `demanda_prevista_ree_mw` |

### Vistes

| Vista | Ús |
|---|---|
| `vw_precio_diario` | Preu mitjà, mínim i màxim de cada dia amb atributs de calendari |
| `vw_demanda_mensual_nacional` | Demanda nacional agregada per mes |
| `vw_punta_diaria` | Punta, hora punta, vall, mitjana i nre. d'hores amb dada de cada dia (`horas` < 23 = dia incomplet a la font) |
| `vw_indicadores_municipio` | Una fila per municipi amb tots els seus indicadors (els fets per municipi, les dades de la seva comunitat i província i l'últim preu de l'aigua). És el que llegeixen la puntuació, els costos, la validació i el dashboard (`cpd.territorio.cargar_indicadores`, decisió I18) |

### Restriccions d'integritat

Claus primàries a totes les taules, claus foranes dels fets a les dimensions, `NOT NULL` a les mesures obligatòries i `CHECK` sobre el nivell territorial. La càrrega és **idempotent**: el fitxer es recrea des de zero a cada execució, de manera que repetir-la mai duplica dades.

## 3.4 Processos ETL

| Pas | Què fa | On |
|---|---|---|
| Extracció | Trosseja el període, consulta l'API amb reintents, desa el JSON original | `REEClient.serie()` |
| Transformació | Converteix a taula llarga, passa dates a UTC i a hora local, agrega quarts d'hora a hores, pivota sèries, elimina duplicats | `electricidad.demanda_diaria()`, `normalizar_precios()`… |
| Validació | Duplicats, buits de calendari, nuls i rangs admissibles per columna | `electricidad.validar()` |
| Càrrega (llac) | Escriu Parquet a `data/processed` i informe JSON | `electricidad.ejecutar()` |
| Càrrega (magatzem) | Construeix dimensions i fets a DuckDB | `warehouse.construir()` |

Rangs de validació: demanda diària entre 200.000 i 1.200.000 MWh; preus entre -500 i 3.000 €/MWh (límits tècnics del mercat europeu harmonitzat).

## 3.5 Consultes d'exemple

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

## 3.6 Còpies de seguretat i manteniment

- La zona bruta és la font de veritat local: n'hi ha prou amb copiar-la per reconstruir tota la resta sense connexió.
- Si la zona bruta es perd, es torna a descarregar amb `python -m cpd descargar`.
- Actualització recomanada: executar `descargar`, `warehouse` i `entrenar` un cop per setmana (es pot programar amb el Programador de tasques de Windows o amb `cron`).

## 3.7 Indicadors territorials (integració del mòdul d'Arnau Higueras)

Els ETL de `cpd.etl` (connectivitat, infraestructura, relleu, sismicitat, aigua, renovables i socioeconomia) escriuen una taula Parquet per font a `data/processed/`, amb la mateixa clau `codigo_ine` que `municipios.parquet` i una fila per cadascun dels seus 8.132 municipis (sense fila, la dada és nul·la i, si s'imputa, hi ha una columna `<x>_imputado`). Les dades per comunitat (`codigo_ccaa`) i província (`cpro`) tenen la seva pròpia taula.

```mermaid
flowchart LR
    A[data/raw] --> B[cpd.etl.*]
    B --> C[data/processed/*.parquet]
    C --> D[cpd.territorio.cargar_indicadores]
    C --> E[cpd.warehouse.construir]
    D --> F[viabilidad, costes, validacion, dashboard]
    E --> G[(cpd.duckdb)]
```

`cpd.territorio.cargar_indicadores()` uneix totes les taules en una sola per `codigo_ine`. És l'única entrada de la puntuació, els costos, la validació i el dashboard, de manera que els quatre veuen les mateixes dades. Si una taula encara no s'ha generat, s'omet amb un avís i els seus criteris queden pendents.

### Taules noves a `data/processed/`

| Fitxer | Clau | Columnes |
|---|---|---|
| `conectividad_municipios.parquet` | `codigo_ine` | `cobertura_ftth`, `cobertura_100mbps`, `cobertura_1gbps`, `anio_cobertura`, `dist_ixp_km`, `ixp_cercano` |
| `infraestructura_municipios.parquet` | `codigo_ine` | `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km`, `dist_puerto_km`, `pct_suelo_industrial` |
| `relieve_municipios.parquet` | `codigo_ine` | `pendiente_media_pct`, `pct_terreno_llano` |
| `sismicidad_municipios.parquet` | `codigo_ine` | `sismicidad_ab_g`, `sismicidad_listado` |
| `agua_municipios.parquet` | `codigo_ine` | `estres_hidrico_score`, `estres_hidrico_2050`, `estres_hidrico_cat`, `estres_hidrico_imputado`, `estres_hidrico_ratio`, `estres_hidrico_indice`, `estres_hidrico_2050_ratio`, `estres_hidrico_2050_indice`, `riesgo_sequia`, `variabilidad_interanual`, `variabilidad_estacional` |
| `renovables_ccaa.parquet` | `codigo_ccaa` | `anio`, `pct_renovable` (fracció 0-1) |
| `socioeconomia_ccaa.parquet` | `codigo_ccaa` | `salario_medio_eur`, `salario_medio_imputado`, `pct_estudios_superiores` |
| `precio_suelo_provincia.parquet` | `cpro` | `provincia`, `precio_suelo_urbano_eur_m2`, `precio_suelo_imputado` |
| `precio_agua.parquet` | `anio` | `precio_agua_eur_m3` (nacional) |
| `mapa_municipios.geojson` | `codigo_ine` | Polígons simplificats per al mapa |

### Fets nous al magatzem

| Taula | Gra | Mesures | Files |
|---|---|---|---|
| `fact_conectividad_municipio` | Municipi | Cobertures FTTH, 100 Mbps i 1 Gbps, any, distància a l'IXP i nom de l'IXP | 8.132 |
| `fact_infraestructura_municipio` | Municipi | Distància a subestacions de 220 i 400 kV i al port; % de sòl industrial | 8.132 |
| `fact_relieve_municipio` | Municipi | Pendent mitjà i % de terreny pla | 8.132 |
| `fact_sismicidad_municipio` | Municipi | Acceleració sísmica bàsica i si figura a l'annex 1 | 8.132 |
| `fact_agua_municipio` | Municipi | Estrès hídric actual, a 2050, categoria i marca d'imputació; ràtio extraccions/recurs i índex d'estrès sense topall (actual i 2050); risc de sequera, variabilitat interanual i estacional | 8.132 |
| `fact_demografia_municipio` | Municipi | Edat mitjana, % de menors de 18 i de 65 o més, renda neta per persona (INE, ADRH), atur registrat mitjà i el seu % sobre la població de 18 a 64 (SEPE) | 8.132 |
| `fact_inundacion_municipio` | Municipi | % de la superfície dins de la làmina d'inundació de 100 anys (SNCZI); només si s'han descarregat les làmines a mà (2.15) | 0 fins a la descàrrega |
| `fact_renovables_ccaa` | Any × comunitat | `pct_renovable` | 19 |
| `fact_socioeconomia_ccaa` | Comunitat | Salari mitjà (i si està imputat) i % de població amb estudis superiors | 19 |
| `fact_suelo_provincia` | Província | Preu del sòl urbà (€/m²) i si està imputat | 52 |
| `fact_precio_agua` | Any | Preu de l'aigua (€/m³, INE) | 1 |
| `dim_cpd_existente` | CPD real | Font (PeeringDB o OpenStreetMap), nom, operador i coordenades | 145 |

Les cinc primeres tenen com a clau primària `codigo_ine` amb clau forana a `dim_municipio`; les de comunitat i província apunten a `dim_territorio`. Des de la decisió I18 es carreguen totes les taules de `data/processed` que fan servir la puntuació i els costos, i la vista `vw_indicadores_municipio` les uneix.

La càrrega continua sent idempotent i les taules que falten a `data/processed` s'ometen.

```python
from cpd.warehouse import consultar

# Municipios con mejor cobertura de 1 Gbps y cerca de un punto neutro
consultar("""
    SELECT m.nombre, c.cobertura_1gbps, c.dist_ixp_km, c.ixp_cercano
    FROM fact_conectividad_municipio c JOIN dim_municipio m USING (codigo_ine)
    WHERE c.cobertura_1gbps >= 0.99 ORDER BY c.dist_ixp_km LIMIT 10
""")
```

### Sortides de models noves

| Carpeta | Contingut | Es genera amb |
|---|---|---|
| `models/costes/` | `costes_<preset>.csv` (una fila per municipi) i `resumen.json` | `python -m cpd costes` |
| `models/validacion/` | `metricas.json` de la validació amb CPD reals i `probabilidad_municipios.csv` (semblança al mercat de cada municipi, decisió I17) | `python -m cpd validar` |
