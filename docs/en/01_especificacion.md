> 🌐 [Castellano](../01_especificacion.md) · **English** · [Català](../ca/01_especificacion.md)

# 1. Project specification

## 1.1 Context

The growth of cloud computing and artificial intelligence is multiplying the construction of data centres. Choosing where to install them is a strategic decision: a high-capacity data centre consumes as much electricity as a medium-sized city, needs water for cooling, low-latency connectivity and industrial land, and operates for 15-20 years.

A technology company wants to build a high-capacity data centre in Spain and needs a tool that analyses and predicts the **viability of each municipality** from public data.

## 1.2 Problem definition

Following the guide *How to approach an AI project*:

| Element | Definition |
|---|---|
| **System objective** | Give each Spanish municipality a viability score from 1 to 10 (calculated from a 0-100 score) for a data centre with given characteristics, and forecast how the factors that determine its operational sustainability (electricity demand, energy price, resources) will evolve in the short and medium term. |
| **Initial conditions** | Characteristics of the data centre (IT power, PUE, cooling, traffic, investment…) and heterogeneous territorial data spread across dozens of public sources with different formats, granularities and periods. |
| **Final conditions** | The user obtains: a ranking of municipalities with their score and its justification by factor; 10-year forecasts of demand and electricity price with confidence intervals; and the estimated operating cost and return on investment for the chosen scenario. |

## 1.3 Specific objectives

| No. | Objective in the brief | How it is covered |
|---|---|---|
| 1 | Identify and collect sources | Source catalogue ([report 2](02_origen_datos.md)) and automatic downloads |
| 2 | ETL processes | `cpd.etl` module: extraction with caching, transformation and loading |
| 3 | Clean, transform and validate | Normalisation of dates and time zones, aggregations, quality report |
| 4 | Data Lake and Data Warehouse | `raw` and `processed` zones + star-schema DuckDB ([report 3](03_almacenamiento.md)) |
| 5 | Exploratory analysis | [Report 4](04_analisis_datos.md) |
| 6 | Territorial correlations | Report 4 (territorial indicators in 4.11) |
| 7 | Machine Learning models | Gradient boosting for the short term and validation classifier with real data centres (4.13) |
| 8 | Scenario simulator | Data centre parameters → consumption, cost and weight on the grid |
| 9 | Dashboards | [Reports 5 and 6](05_visualizacion.md) |
| 10 | Time series | Holt-Winters (consumption) and AR(1) with mean reversion (price) over 10 years, with intervals |

## 1.4 Scope and modules

The project is divided into modules, each with its own owner, integrated into a single Python package (`cpd`):

| Module | Question in the brief it answers | Owner |
|---|---|---|
| **Electricity consumption** | How will electricity demand evolve over the next 10 years? What impact will the data centre have on local resources? | Mario Pérez |
| **Electricity price** | What operating cost is expected? (energy is between 40 % and 60 % of a data centre's OPEX) | Mario Pérez |
| **Connectivity** | Are there fibre, internet exchange points and low latency? | Arnau Higueras |
| **Electricity grid, relief, seismicity and water** | Is there a substation nearby? Is the terrain flat and free of seismic risk? Is there water risk? | Arnau Higueras |
| **CAPEX and OPEX costs** | How much does it cost to build and operate a data centre in each municipality? | Arnau Higueras |
| **Validation with real data centres** | Do the indicators explain where the market is? | Arnau Higueras |
| Land, risks and demographics | Which areas have the lowest environmental risk and the most staff? | Arnau Higueras |
| Score, simulator and dashboard | Which municipalities are the most suitable? What will the return on investment be? | Shared |

## 1.5 Functional requirements

| ID | Requirement | Priority | Status |
|---|---|---|---|
| RF-01 | Automatically download national daily electricity demand since 2011 | High | Done |
| RF-02 | Download monthly demand by autonomous community since 2015 | Medium | Done |
| RF-03 | Download the hourly day-ahead market price and the PVPC since 2014 | High | Done |
| RF-04 | Save the original responses (raw zone) and do not repeat downloads of closed periods | High | Done |
| RF-05 | Validate the quality of each table (duplicates, gaps, nulls, ranges) and generate a report | High | Done |
| RF-06 | Load the clean data into a Data Warehouse queryable with SQL | High | Done |
| RF-07 | Predict daily demand for the next 90 days with a confidence interval | High | Done |
| RF-08 | Predict monthly demand for the next 10 years with a confidence interval | High | Done |
| RF-09 | Predict the daily and monthly electricity price with an interval | High | Done |
| RF-10 | Convert the daily price forecast to hours using the recent hourly profile | Medium | Done |
| RF-11 | Calculate a data centre's consumption from its IT power, PUE and load factor, and its weight on demand | High | Done |
| RF-12 | Calculate the data centre's monthly energy cost in optimistic, central and pessimistic scenarios | High | Done |
| RF-13 | Compare each model with baseline models through backtesting and save the metrics | High | Done |
| RF-14 | Offer all operations from a command line | Medium | Done |
| RF-18 | Download AEMET daily temperature (18 stations, since 2011) and its 7-day forecast, and calculate a national temperature weighted by demand | High | Done |
| RF-19 | Use temperature (observed and forecast) as a variable in the daily consumption model | High | Done |
| RF-20 | Download peninsular demand every 5 minutes (since 2019) and obtain hourly demand, the peak and REE's official forecast | High | Done |
| RF-21 | Predict the daily (30 days) and monthly (10 years) peak power, compare it with the REE forecast and calculate the weight of a data centre on the peak | High | Done |
| RF-15 | Viability score 1-10 per municipality (from a 0-100 score) | High | Done (seven dimensions: climate, energy, connectivity, talent, transport, land and water; score in half points and rank range if the weights change) |
| RF-22 | Integrate the 8,132 INE municipalities with population, area and coordinates | High | Done |
| RF-23 | Calculate the recent climate of each municipality with all AEMET stations | High | Done |
| RF-24 | Exclude municipalities by minimum conditions and explain the strong and weak point of each | Medium | Done |
| RF-25 | Validate the score with existing data centres (PeeringDB) | Medium | Done |
| RF-26 | Take transport accessibility (motorway and airport) into account as a score factor, without a predictive model | High | Done |
| RF-27 | Find the best location within a chosen zone (communities or provinces) | High | Done |
| RF-28 | Measure for each municipality the fibre coverage and the distance to the nearest internet exchange point | High | Done |
| RF-29 | Measure for each municipality the distance to 220 and 400 kV substations and to ports, industrial land, relief, seismicity and water stress | High | Done |
| RF-30 | Calculate the CAPEX and OPEX of a data centre in each municipality, with a low-central-high range and fit warnings | High | Done |
| RF-31 | Validate with an ML classifier (spatial validation and SHAP) whether the indicators explain where data centres are | Medium | Done (with the climate data; its probability is shown as "market similarity", decision I17) |
| RF-32 | Clickable municipality map with score and cost card | High | Done |
| RF-16 | Interactive dashboard with scenario simulator | High | Done (single page with map, profile, ranking and simulator) |
| RF-17 | Return-on-investment estimate | Medium | Done (ROI and payback years in the profile, decision I16) |
| RF-33 | Data centre requirements (minimum renewables, maximum latency and maximum WUE) that exclude municipalities, with a warning if none is left | Medium | Done (decision I20) |
| RF-34 | Interface in Spanish, English and Catalan | Low | Done (decision I14) |
| RF-35 | Dashboard usable after cloning, with no keys or downloads | High | Done (decision I29) |
| RF-36 | Documentation website with user manual, links between terms and video page | High | Done (decision I31) |

## 1.6 Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| RNF-01 | Reproducibility | The whole pipeline is regenerated from scratch with documented commands; the models use fixed seeds. |
| RNF-02 | Maintainability | Code in a package with separate modules (ETL, storage, variables, models); main functions documented. |
| RNF-03 | Quality | Automated tests (pytest) and style checking (ruff) on every Pull Request through GitHub Actions, on Python 3.11, 3.12 and 3.13. |
| RNF-04 | Performance | An analytical query over the whole hourly history (more than 100,000 rows) responds in under 1 s thanks to DuckDB and columnar Parquet. |
| RNF-05 | Robustness | Downloads retry with exponential backoff and fail with a clear message; the cache allows resuming. |
| RNF-06 | Portability | Works on Windows, Linux and macOS without a database server. |
| RNF-07 | Scalability | Columnar storage and chunked downloads allow adding sources and years without changing the architecture. |
| RNF-08 | Security and privacy | Only public and aggregated data are used (no personal data, in compliance with the GDPR); credentials (AEMET key) go in `.env`, outside version control, and are never shown in the logs. |
| RNF-09 | Transparency | Each prediction is accompanied by its confidence interval and by the validation metrics against baseline models. |
| RNF-10 | Licences | The licence of each source is respected and cited (CC BY 4.0 for REE, etc.). |

## 1.7 Use cases

| ID | Actor | Use case | Result |
|---|---|---|---|
| CU-01 | Data analyst | Update the data | Runs `python -m cpd descargar`; only the new periods are downloaded and quality is validated. |
| CU-02 | Data analyst | Retrain the models | Runs `python -m cpd entrenar consumo` / `precio`; obtains the metrics against the baseline models and the new forecasts. |
| CU-03 | Expansion manager | Learn how demand will evolve | Consults the 10-year forecast with its interval. |
| CU-04 | Expansion manager | Estimate the electricity cost of an X MW data centre | Enters IT power, PUE and load factor and obtains the annual cost in three scenarios. |
| CU-05 | Expansion manager | Compare municipalities | Sorts the municipalities by viability score. |
| CU-06 | Expansion manager | Consult a municipality on the map | Clicks and sees its score, the breakdown by dimension and the CAPEX and OPEX of the configured data centre. |

## 1.8 Architecture

```
                    ┌────────────────────── Fuentes externas ──────────────────────┐
                    │  REE (demanda, precios)  INE  CNMC  SETELECO  PeeringDB ...   │
                    └──────────────────────────────┬────────────────────────────────┘
                                                   │  cpd.etl  (extracción con caché y reintentos)
                                                   ▼
   Data Lake ┌─ data/raw/        zona bruta: respuestas originales (JSON, CSV, XLSX)
             └─ data/processed/  zona refinada: tablas limpias y validadas (Parquet)
                                                   │  cpd.warehouse
                                                   ▼
   Data Warehouse   data/warehouse/cpd.duckdb  (modelo en estrella)
                                                   │
                     ┌─────────────────────────────┼─────────────────────────────┐
                     ▼                             ▼                             ▼
           cpd.features (variables)      cpd.models (consumo, precio)    puntuación / simulador
                                                   │
                                                   ▼
                                 models/  (modelos, métricas, previsiones)
                                                   │
                                                   ▼
                                    CLI (python -m cpd)  ·  Dashboard
```

### Knowledge and inference model

- **Knowledge**: the historical data in the Data Warehouse plus expert knowledge encoded as variables (public holidays, bridge days, exceptional events such as the lockdown or the gas crisis, physical formulas for a data centre's consumption: power × PUE × hours).
- **Learning**: supervised. Gradient boosting of decision trees for the short term; exponential smoothing (consumption) and an autoregressive model with mean reversion (price) for the long term.
- **Inference**: recursive prediction (each predicted day feeds the next) and trajectory simulation for the intervals.
- **Uncertainty**: all forecasts carry a 90 % interval. In the short term it is calibrated with the actual backtesting errors; in the long term it is obtained by simulating 1,000 trajectories of the model.
- **Evaluation**: rolling-origin temporal validation and mandatory comparison with naive models (a model is only accepted if it beats them).

## 1.9 Technologies

| Layer | Technology | Reason |
|---|---|---|
| Language | Python 3.11+ | Standard in data science |
| Data | pandas, PyArrow (Parquet) | In-memory tables and compressed columnar storage |
| Data Warehouse | DuckDB | Embedded analytical database, serverless, standard SQL |
| Machine Learning | scikit-learn | `HistGradientBoostingRegressor` |
| Time series | statsmodels | Holt-Winters and SARIMAX with confidence intervals |
| Calendar | holidays | National public holidays of Spain |
| Visualisation | matplotlib, Plotly, Streamlit | Reports and dashboard |
| Geodata | GeoPandas, Shapely, rasterio | Municipal boundaries, distances and slope |
| Explainability | SHAP | Contribution of each variable to the validation classifier |
| Map | pydeck (deck.gl) | 8,132 polygons with WebGL and click selection |
| Quality | pytest, ruff, GitHub Actions | Tests, style and CI |
| Documentation | MkDocs Material | Documentation website with search, versioned with the code |
