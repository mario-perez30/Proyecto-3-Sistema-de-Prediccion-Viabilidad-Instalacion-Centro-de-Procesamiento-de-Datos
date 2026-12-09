> 🌐 [Castellano](../02_origen_datos.md) · **English** · [Català](../ca/02_origen_datos.md)

# 2. Data source report

This report documents where each piece of data comes from, how it is obtained, how often it is updated and under what licence it is used.

## 2.1 Electricity: Red Eléctrica de España (REData)

| Attribute | Value |
|---|---|
| Organisation | Red Eléctrica de España (Redeia group), the electricity system operator |
| Access | Public REST API `https://apidatos.ree.es/es/datos/...`, no key required |
| Format | JSON (`included[].attributes.values[] = {value, percentage, datetime}`) |
| Licence | Free reuse with citation of the source (Red Eléctrica / REData) |
| Update | Daily. The previous day's demand is published first thing in the morning; the next day's price after the market clearing (~13:00) |
| Code | `src/cpd/etl/ree_client.py`, `src/cpd/etl/electricidad.py` |

### Datasets downloaded

| Table | API resource | Granularity | Period | Unit |
|---|---|---|---|---|
| National demand | `demanda/evolucion` | Daily | 2011 → yesterday | MWh |
| Demand by autonomous community | `demanda/evolucion` with `geo_limit=ccaa&geo_ids=<id>` | Monthly | 2015 → last month | MWh |
| Peninsular real-time demand (actual and REE forecast) | `demanda/demanda-tiempo-real` | Every 5 minutes, aggregated to hours (mean and peak). One month per query | 2019 → yesterday | MW |
| Day-ahead market price (spot) | `mercados/precios-mercados-tiempo-real` | Hourly (quarter-hourly since 1-10-2025) | 2014 → yesterday | €/MWh |
| PVPC (regulated tariff) | `mercados/precios-mercados-tiempo-real` | Hourly | 2014 → yesterday | €/MWh |

### API limits and how they are handled

The API limits the period of each query according to its granularity: an hourly query cannot exceed one month and a daily one cannot exceed one year. If more is requested, it returns a generic error ("Los datos solicitados no están disponibles"). The client:

1. **Splits** the period into years (daily and monthly) or months (hourly), aligned with the calendar.
2. **Retries** each query up to 4 times with exponential backoff (1, 2, 4, 8 s).
3. **Saves** each response in `data/raw/ree/<recurso>/<inicio>_<fin>_<granularidad>.json`. Chunks for closed periods are not requested again; the chunk containing the current date is, because it is still changing.

### Autonomous community identifiers (`geo_ids`)

Andalucía 4 · Aragón 5 · Cantabria 6 · Castilla-La Mancha 7 · Castilla y León 8 · Cataluña 9 · País Vasco 10 · Principado de Asturias 11 · Ceuta 12 · Comunidad de Madrid 13 · Navarra 14 · Comunitat Valenciana 15 · Extremadura 16 · Galicia 17 · Illes Balears 18 · Canarias 19 · La Rioja 20 · Región de Murcia 21 · Melilla 8745.

### Peculiarities found

- **Time zone**: the API returns dates with an offset (`+01:00` in winter and `+02:00` in summer). They are converted to UTC to have a unique key per hour and to Madrid local time for the analysis. The last Sunday in October has 25 hours and the one in March has 23.
- **Quarter-hourly market**: since 1 October 2025 the day-ahead market clears every 15 minutes. To have a homogeneous series from 2014, the hourly mean of the four quarter-hours is calculated.
- **Demand every 5 minutes**: it only exists from 01-01-2019. About 11 days have 18 hours without readings in the source itself; they are left as gaps. The blackout of 28-04-2025 is kept as real data.
- **Melilla without data**: the API always returns a 502 error for Melilla's demand (`geo_id` 8745). The ETL logs it as a warning and continues with the other 18 autonomous communities and cities.
- **Zero and negative prices**: since 2024, hours with a price of 0 or below are frequent (about 800-950 a year) because of excess solar and wind production. They are real data and are not removed, but they rule out the use of logarithms or the percentage error (MAPE) in the daily price models.

## 2.2 Temperature: AEMET OpenData

| Attribute | Value |
|---|---|
| Organisation | Agencia Estatal de Meteorología (AEMET) |
| Access | REST API `https://opendata.aemet.es/opendata/api/...` with a **free key** (`AEMET_API_KEY` in `.env`) |
| Format | JSON in two steps: the query returns a temporary URL with the data. Numbers use a decimal comma |
| Licence | Reuse with citation of the source ("© AEMET") |
| Limits | 6 months per daily-data query; only a few requests per minute (HTTP 429) |
| Code | `src/cpd/etl/aemet.py` |

| Table | Resource | Content | Period |
|---|---|---|---|
| Temperature by station | `valores/climatologicos/diarios/datos/.../estacion/<lista>` | Daily mean, maximum and minimum temperature from 18 stations (one per community: the airport or the observatory of the capital) | 2011 → ~2 days ago |
| National temperature | Calculated | Daily mean weighted by the **electricity demand of each community**, plus heating and cooling degree days | Same |
| Forecast | `prediccion/especifica/municipio/diaria/<INE>` | Maximum and minimum for the next 7 days in the municipality of each station | Next 7 days |

Stations used: Sevilla Aeropuerto (AN), Zaragoza Aeropuerto (AR), Santander Aeropuerto (CB), Toledo (CM), Valladolid (CL), Barcelona Aeropuerto (CT), Bilbao Aeropuerto (PV), Asturias Aeropuerto (AS), Ceuta (CE), Madrid Retiro (MD), Pamplona Aeropuerto (NC), València (VC), Badajoz Aeropuerto (EX), Santiago de Compostela Aeropuerto (GA), Palma de Mallorca Aeropuerto (IB), Gran Canaria Aeropuerto (CN), Logroño Aeropuerto (RI) and Murcia (MC).

## 2.3 Territory: INE, Eurostat GISCO, AEMET (all stations), transport and PeeringDB

| Source | File or resource | Use | Licence |
|---|---|---|---|
| INE | `diccionario26.xlsx` (list of municipalities) | INE code, name and community of the 8,132 municipalities | Reuse with citation |
| INE | `pobmun.zip` (population register 1996-2025) | Population in 2025 and 2015 | Reuse with citation |
| Eurostat GISCO | `LAU_RG_01M_2024_4326.geojson` (150 MB, downloaded once) | Area and centroid of the main polygon of each municipality | © EuroGeographics, with citation |
| AEMET | Inventory and daily data of the 926 stations (2023-2025), in batches of 25 | Recent climate of each municipality (nearest station) | © AEMET |
| PeeringDB | `api/fac?country=ES` | 69 existing data centres with coordinates, to validate the score | Reuse with citation |
| OpenStreetMap (Overpass API) | `telecom=data_center` and `building=data_center` (queried on 03-12-2026) | 98 elements; the 22 within 500 m of a PeeringDB one are discarded. Together with the 69 from PeeringDB they make 145 centres, 99 of them in Spanish municipalities (51 municipalities), for the M4 validation (`etl/centros_datos.py`) | ODbL, © OpenStreetMap contributors |
| OpenStreetMap (Overpass API) | `highway=motorway_junction` nodes in Spain | 9,968 motorway and dual-carriageway exits: distance to the nearest one | ODbL, © OpenStreetMap contributors |
| OurAirports | `airports.csv` | 42 large or medium Spanish airports with scheduled flights: distance to the nearest one | Public domain |

The INE Excel files change the header row depending on the year; the reader detects it by looking for the `CPRO` column.

The public Overpass servers are often overloaded. The ETL retries with increasing waits and, if necessary, uses a second server. It only queries them the first time: afterwards it reads the copy in `data/raw/osm`.

## 2.4 Connectivity (Arnau Higueras's module)

The full catalogue, with the URL and licence of each source, is in [`data/FUENTES.md`](../../data/FUENTES.md). Code: `src/cpd/etl/conectividad.py`.

| Source | Content | Use | Licence |
|---|---|---|---|
| Secretaría de Estado de Telecomunicaciones (SETID), broadband coverage | % of households in each municipality with FTTH, with 100 Mbps and with 1 Gbps at peak demand, June 2023 to 2025 (sheet `Municipio_%hogar`) | `cobertura_ftth`, `cobertura_100mbps`, `cobertura_1gbps` (fraction 0-1) for the latest year with data (2025) | Open data of the Spanish central government (AGE), reuse with citation |
| PeeringDB (`ix`, `ixfac`, `fac`) | 18 internet exchange points (IXPs) in Spain; each is placed at the mean of the coordinates of the data centres where it has a presence | `dist_ixp_km` and `ixp_cercano`: straight-line distance from the municipality centroid | Reuse with citation |

Peculiarity: PeeringDB gives the two ESpanix exchanges in Barcelona and Madrid the coordinates of Irueste (Guadalajara), 66 km from Madrid and 434 km from Barcelona. They are corrected by hand (`CORRECCIONES_IXP`) so as not to distort the distance for 3,500 municipalities.

Result (`data/processed/conectividad_municipios.parquet`, 8,132 rows, no nulls): median FTTH coverage of 91.6 % and 1 Gbps coverage of 89.9 %; 877 municipalities with fewer than half of households on fibre; median of 180 km to the nearest IXP and 683 municipalities within 50 km of one.

The other connectivity sources that Arnau downloaded (CNMC speed test, Ookla, TeleGeography, CNMC provincial series) are left out of the integration: they do not enter the score and their download is not part of `python -m cpd descargar` (see section 9.7).

## 2.5 Pending sources (remaining modules)

| Area | Planned source | Variables in the brief |
|---|---|---|
| Land and hazards | Catastro | Available land (flood risk is ready in 2.15, pending the manual download) |
| Electricity grid | REE (access capacity at nodes), CNMC | Grid capacity at nodes (today only the distance to the substation is measured) |

Climate (AEMET), water, connectivity, seismicity and relief are already integrated (sections 2.2, 2.3 and 2.7 to 2.14).

## 2.6 Data quality

Each ETL run generates `data/processed/validacion_electricidad.json` with, for each table: number of rows, period, nulls per column, duplicates, gaps in the calendar and out-of-range values. The results of the latest run are in the [analysis report](04_analisis_datos.md#41-data-quality).

## 2.7 Electricity infrastructure, ports and industrial land (OpenStreetMap)

Code: `src/cpd/etl/infraestructura.py`. Three queries to the Overpass API (ODbL), with the same retry policy as transport; the responses are saved in `data/raw/osm` and are not repeated.

| Variable | Origin | Calculation |
|---|---|---|
| `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km` | `power=substation` | Maximum voltage from the `voltage` tag; straight-line distance to the nearest substation of at least 220 kV and of at least 400 kV |
| `dist_puerto_km` | `landuse=port`, `harbour=yes` | Marinas, yacht clubs and leisure harbours are excluded by name |
| `pct_suelo_industrial` | `landuse=industrial` | % of the municipal area occupied by industrial estates, merging overlaps and using the GISCO boundaries in EPSG:3035 |

Result (8,132 rows, no nulls): median of 16.1 km to a substation of 220 kV or more and 27.0 km to one of 400 kV; 2,445 municipalities within 10 km of the former; 3,998 municipalities with some industrial land (the rest have 0 %). Limitation: OpenStreetMap is crowd-sourced and some substation or industrial estate may be missing.

## 2.8 Relief: Copernicus DEM GLO-90

Code: `src/cpd/etl/relieve.py`. 90 m digital terrain model (AWS Open Data, no registration), in 408 tiles of 1° x 1° covering Spain (those that do not exist in the bucket are sea and return 404). Each tile is resampled to about 180 m and the slope in % is calculated with Horn's method; the zonal statistics use the GISCO boundaries. Output: `pendiente_media_pct` and `pct_terreno_llano` (cells with a slope below 5 %). Median of mean slope: 7.6 %; 1,817 municipalities with at least 80 % flat terrain. Licence: Copernicus DEM, free use with attribution.

## 2.9 Seismicity: NCSR-02 (BOE)

Code: `src/cpd/etl/sismicidad.py`. Annex 1 of the Seismic-Resistant Construction Standard (NCSR-02, BOE 11-10-2002) lists the municipalities with a basic seismic acceleration `ab` of 0.04 g or more. The table is extracted from the PDF with `pdfplumber` and matched with the INE by province and normalised name (manual aliases for name changes). Municipalities not listed are given 0 g. Result: 2,608 municipalities listed and 5,524 with 0 g; maximum of 0.25 g. Reuse with citation of the BOE (Law 37/2007).

## 2.10 Water stress: WRI Aqueduct 4.0

Code: `src/cpd/etl/agua.py`. The global Aqueduct 4.0 ZIP (CC BY 4.0) contains the world's sub-basins. The current water stress (`bws_score`, 0-5, and its category 0-4) and the 2050 business-as-usual scenario (`bau50_ws_x_s`) are used. Each municipality receives the value of the sub-basin in which its centroid falls; if there is no data or it falls outside, the nearest valid sub-basin (`estres_hidrico_imputado`: 3 municipalities). Result: median of 3.7 in 2025 and 4.6 in 2050 (scale 0-5); 3,358 municipalities in the highest category (4).

The `bws_score` **saturates at 5** (withdrawals/resource ratio of 1.6 or more) and ties at the maximum for 1,783 municipalities. For that reason the ETL adds uncapped fields from the same Aqueduct table:

| Field | Aqueduct | Content |
|---|---|---|
| `estres_hidrico_ratio` and `estres_hidrico_2050_ratio` | `bws_raw`, `bau50_ws_x_r` | Withdrawals/renewable resource ratio, current and for 2050 |
| `estres_hidrico_indice` and `estres_hidrico_2050_indice` | derived | `1 + log2(ratio / 0,1)`: Aqueduct's logarithmic scale without a cap (1 = 10 %, 4 = 80 %, 5 = 160 %; 0 below 5 %). In Spain it ranges from 0 to 7.6, with a median of 3.7 |
| `riesgo_sequia` | `drr_score` | Drought risk, 0-5 |
| `variabilidad_interanual` | `iav_score` | Interannual supply variability, 0-5 |
| `variabilidad_estacional` | `sev_score` | Seasonal variability, 0-5 |

Aqueduct measures the sub-basin in which the municipality falls; large cities are supplied from reservoirs in other sub-basins, so the local value may exaggerate their supply risk (section 4.11 of the [analysis report](04_analisis_datos.md)).

## 2.11 Data by community and province

| Source | Content | Use | Licence |
|---|---|---|---|
| REE (REData), `generacion/evolucion-renovable-no-renovable` | Renewable and non-renewable generation of each community, latest full year (2025) | `pct_renovable` (`renovables_ccaa.parquet`) | CC BY 4.0, citation of REE |
| INE, table 28191 (EAES) | Mean annual salary by community | `salario_medio_eur`; Ceuta and Melilla are imputed with the weighted national mean | Reuse with citation of the INE |
| INE, table 66018 (EPA) | % of the population with higher education by community | `pct_estudios_superiores` | Same |
| INE, table 74959 | Unit cost of water (€1.09/m³, 2024, national) | `precio_agua_eur_m3` for the costs | Same |
| MIVAU, Boletín Estadístico | Mean price per m² of urban land by province (mean of the quarters of the latest full year) | `precio_suelo_urbano_eur_m2` for the costs; Ceuta and Melilla take the nearest province | Reuse of public sector information with citation |

Code: `src/cpd/etl/renovables.py` and `socioeconomia.py`. There is no open source for industrial land prices: urban land is used and the costs correct it with a factor (section 4.12). `renovables_ccaa` has 19 rows and since decision I18 all 19 reach the warehouse (Melilla used to be lost because `dim_territorio` did not include it).

## 2.12 Municipality map

Code: `src/cpd/etl/geometrias.py`. It starts from the same GISCO GeoJSON (LAU 2024) that `municipios` already uses and simplifies it topologically (`coverage_simplify`, 300 m tolerance in EPSG:3035, 5 decimals) so that neighbours have no gaps or overlaps. It writes `data/processed/mapa_municipios.geojson` (8,132 polygons, about 6 MB; limit of 15 MB), which the "Mapa" tab of the dashboard draws.

## 2.13 Demographics, income and unemployment: INE (ADRH) and SEPE

Code: `src/cpd/etl/demografia.py` → `demografia_municipios.parquet` (8,132 rows; decision I19).

| Source | Content | Variables | Licence |
|---|---|---|---|
| INE, Household Income Distribution Atlas, table 30832 | Demographic indicators by municipality, latest year (2024) | `edad_media`, `pct_menor_18`, `pct_65_mas` (ageing) | Free reuse citing the INE |
| INE, ADRH, table 30824 | Average income by municipality (2024) | `renta_neta_persona_eur` (8 municipalities without data) | Same |
| SEPE, open data, registered unemployment by municipality | Registered unemployed for each month of 2025 | `paro_registrado` (mean of the 12 months) and `paro_registrado_pct` | SEPE open data, with citation |

- The ADRH CSV files include districts and census sections and weigh about 400 MB each. When they are downloaded, only the municipal rows are kept (about 35 MB): that is the raw zone left in `data/raw/ine_adrh`.
- There is no active population by municipality, so the rate is computed over the population aged 18 to 64 from the ADRH: **it is a registered unemployment indicator, not the Labour Force Survey unemployment rate**. The median is 6.5 %. In very small municipalities it can exceed 100 %, because SEPE assigns unemployed people by address and the population aged 18 to 64 is very low.
- SEPE publishes municipalities with fewer than 5 unemployed as "<5"; the midpoint (2.5) is used.

## 2.14 Humidity and wind: AEMET

They come from the same daily data of the ~900 stations as the climate (2.3), which already included the mean relative humidity (`hrMedia`), the mean wind speed (`velmedia`) and the maximum gust (`racha`). Many stations do not measure wind, so each variable is taken from the nearest station that measures it with at least 80 % of days with data, not from the station assigned for temperature. Variables: `humedad_media_pct`, `viento_medio_ms` and `racha_max_ms` in `clima_municipios.parquet`.

## 2.15 Flood risk: SNCZI (MITECO)

Code: `src/cpd/etl/inundacion.py` → `inundacion_municipios.parquet`. The variable `pct_inundable_t100` is the % of the municipality's area inside the 100-year return period flood extent, the medium-probability scenario used by land-use regulations. A 0 means there is no **mapped** flood zone: the SNCZI only covers the Areas of Potential Significant Flood Risk.

**Manual download.** MITECO's download portal asks to solve a CAPTCHA, so the ETL cannot fetch the files. `laminasPB-q100.zip` (peninsula and Balearics) and `laminasCanarias-q100.zip` must be downloaded by hand from the [flood extent page](https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/zi-lamina.html) and placed in `data/raw/snczi/`. Without them, `python -m cpd descargar` logs a warning, the indicator stays pending and the card does not show it. Licence: free use citing MITECO as author.
