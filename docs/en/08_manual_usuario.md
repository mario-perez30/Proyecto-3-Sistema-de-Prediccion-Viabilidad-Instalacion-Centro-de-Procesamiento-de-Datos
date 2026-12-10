> 🌐 [Castellano](../08_manual_usuario.md) · **English** · [Català](../ca/08_manual_usuario.md)

# 8. End-user manual

This manual explains how to use the platform once installed (see the [installation manual](07_manual_instalacion.md)).

## 8.1 Command line

All operations are launched with `python -m cpd <command>` (or `cpd <command>`) from the project folder, with the virtual environment activated. `python -m cpd --help` shows the help.

| Command | What it does | When to use it |
|---|---|---|
| `python -m cpd descargar` | Downloads demand and prices from REE, and temperature and its 7-day forecast from AEMET; cleans and validates them and saves them in the Data Lake | The first time and every day an updated forecast is wanted |
| `python -m cpd descargar --sin-ccaa` | Same, without demand by autonomous community (faster) | Quick updates |
| `python -m cpd descargar --sin-temperatura` | Same, without AEMET | If there is no AEMET key or AEMET is not responding |
| `python -m cpd warehouse` | Loads the DuckDB Data Warehouse with the clean tables | After each download |
| `python -m cpd entrenar consumo` | Validates and trains the demand models and generates the forecasts | After each download |
| `python -m cpd entrenar punta` | Same for the daily and monthly peak power; it also compares the 1-day prediction with the official REE forecast | After each download |
| `python -m cpd descargar --sin-horaria` | Downloads without the 5-minute demand (the slowest the first time) | Quick updates |
| `python -m cpd entrenar precio` | The same for the electricity price | After each download |
| `python -m cpd puntuar` | Viability score of all municipalities for a data centre (options: `--potencia-mw`, `--pue`, `--factor-carga`, `--poblacion-minima`, `--excluir-islas`, `--comunidad`, `--provincia`, `--top`). Saves `models/viabilidad/puntuacion_municipios.csv` | To compare locations |
| `python -m cpd descargar --sin-territorio` | Same, without the territorial indicators (connectivity, electricity grid, relief, seismicity, water, renewables and socioeconomics) | Quick updates or if OpenStreetMap or WRI are not responding |
| `python -m cpd costes` | CAPEX and OPEX of a 1, 10 and 100 MW data centre (edge, enterprise and hyperscale) in all municipalities. Writes `models/costes/costes_<preset>.csv` and `resumen.json` and checks that the hyperscale CAPEX falls within the reference range | After `entrenar precio` or when an assumption changes |
| `python -m cpd validar` | Validates with the PeeringDB data centres: classifier with spatial validation, SHAP and comparison with the score. Writes `models/validacion/metricas.json` and the `13_validacion_*.png` figures | To check whether the score and the indicators explain where the market is |
| `python -m cpd descargar --sin-municipios` | Downloads without the municipalities or their climate | Quick updates |
| `python -m cpd descargar --sin-transporte` | Same, without the distances to the motorway and the airport | If OpenStreetMap is not responding |
| `python -m cpd puntuar --comunidad MD --comunidad CT` | Searches only in those communities (by code). `--provincia Sevilla` does the same with provinces (INE name); if both options are used, the municipality must meet both. It replaces the last saved result | To choose within a zone |
| `python -m cpd -v <comando>` | Shows the detail of the process (each API query, etc.) | To follow progress or diagnose |

### Example: downloading the data

```
> python -m cpd descargar
[OK] demanda_diaria: 5802 filas (2011-01-01 00:00:00 → 2026-11-19 00:00:00), huecos=0
[OK] demanda_ccaa_mensual: 2520 filas (2015-01-01 00:00:00 → 2026-08-01 00:00:00), huecos=0
[OK] precio_horario: 113016 filas (2013-12-31 23:00:00+00:00 → 2026-11-22 22:00:00+00:00), huecos=0
[OK] temperatura_diaria: 5803 días (2011-01-01 → 2026-11-20), sin dato=0, estaciones de media=17.7
[OK] prevision_temperatura: 7 días (2026-11-23 → 2026-11-29)
```

`[OK]` indicates that the table has passed validation (no duplicates or out-of-range values). `[REVISAR]` indicates that there is something to look at in `data/processed/validacion_electricidad.json`.

### Example: training a model

```
> python -m cpd entrenar consumo
Datos: {'desde': '2011-01-01', 'hasta': '2026-11-22', 'dias': 5805}

Corto plazo (backtesting diario)
  modelo                         MAE          RMSE   MAPE %   MASE
  gradient_boosting         21,395.1      28,264.8     2.94   0.71
  gb_sin_temperatura        26,622.9      33,948.9     3.65   0.88
  gb_climatologia           24,182.4      30,504.9     3.34   0.80
  gb_temperatura_real       16,490.3      21,147.1     2.32   0.55
  ingenuo_semanal           41,251.5      56,689.9     5.69   1.37
  ingenuo_anual             35,762.4      49,543.8     4.89   1.18

Largo plazo (backtesting mensual)
  modelo                         MAE          RMSE   MAPE %   MASE
  holt_winters             610,593.9     808,992.0     2.78   0.89
  ingenuo_anual            722,125.1     947,217.1     3.32   1.05
```

(The UTC dates in the price table correspond to midnight and 23:00 Madrid time.)

How to read the table:

- **MAE**: mean error in the units of the series (MWh/day for consumption, €/MWh for price).
- **MAPE %**: mean error as a percentage (not shown for price because there are days at €0/MWh).
- **MASE**: error compared with the weekly naive model. Below 1, the model beats the naive one.

The good model is the one with **lower MAE and MASE** than the naive models.

`gradient_boosting` is the model that is saved and used: with temperature, the AEMET forecast for the first 7 days and the normal temperature afterwards. The `gb_*` variants are only calculated for comparison (without temperature, with the normal from the first day and with the actual one, which is the theoretical maximum).

## 8.2 Results generated

| File | Content | Columns |
|---|---|---|
| `models/consumo/prevision_diaria.csv` | Demand for the next 90 days | `fecha`, `prediccion`, `inferior`, `superior` (MWh) |
| `models/consumo/prevision_mensual.csv` | Demand for the next 10 years | `mes`, `prediccion`, `inferior`, `superior` (MWh) |
| `models/punta/prevision_diaria.csv` | Hourly peak for the next 90 days | `fecha`, `prediccion`, `inferior`, `superior` (MW) |
| `models/punta/prevision_mensual.csv` | Maximum peak of each month for the next 10 years | `mes`, `prediccion`, `inferior`, `superior` (MW) |
| `models/precio/prevision_diaria.csv` | Price for the next 90 days | `fecha`, `prediccion`, `inferior`, `superior` (€/MWh) |
| `models/precio/prevision_mensual.csv` | Mean monthly price for the next 10 years | `mes`, `prediccion`, `inferior`, `superior` (€/MWh) |
| `models/precio/perfil_horario.csv` | Deviation of each hour from the daily mean | `mes`, `laborable`, `hora`, `desvio_eur_mwh` |
| `models/*/metricas.json` | Validation metrics of each model | — |
| `models/costes/costes_<preset>.csv` | CAPEX, OPEX, lifetime cost and CO₂ of each municipality, with `_bajo` and `_alto` suffixes for the range, and the fit warnings | `codigo_ine`, `capex_*`, `opex_*`, `coste_*`, `co2_*`, `avisos` (amounts in €) |
| `models/costes/resumen.json` | Statistics per preset, extremes, breakdown and effect of the crisis scenario | — |
| `models/validacion/metricas.json` | Classifier metrics, sensitivity, SHAP and comparison with the score | — |

`inferior` and `superior` delimit the **90 % interval**: 9 out of 10 actual values are expected to fall within it.

The CSV files open directly in Excel (comma separator, decimal point).

## 8.3 Using Python: simulating a data centre

```python
import pandas as pd
from cpd.models import consumo, precio

prevision_precio = pd.read_csv("models/precio/prevision_mensual.csv", parse_dates=["mes"])
prevision_demanda = pd.read_csv("models/consumo/prevision_mensual.csv", parse_dates=["mes"])

# CPD de 50 MW de potencia TI, PUE 1,3, funcionando al 75 % de media, desde enero de 2028
coste = precio.coste_energia_cpd(prevision_precio, potencia_it_mw=50, pue=1.3, factor_carga=0.75,
                                 cargos_eur_mwh=0)
impacto = consumo.anadir_cpd(prevision_demanda, potencia_it_mw=50, pue=1.3, factor_carga=0.75,
                             inicio="2028-01-01")

print(coste.groupby(coste["mes"].dt.year)[["coste_optimista_eur", "coste_eur", "coste_pesimista_eur"]].sum())
print(impacto[["mes", "consumo_cpd_mwh", "peso_cpd_pct"]].tail())
```

| Parameter | Meaning | Typical values |
|---|---|---|
| `potencia_it_mw` | Power of the IT equipment | 5-20 MW (medium), 50-200 MW (hyperscale) |
| `pue` | *Power Usage Effectiveness*: total energy / IT energy | 1.1-1.2 (very efficient), 1.3-1.5 (usual), > 1.6 (old) |
| `factor_carga` | Mean use relative to installed power | 0.6-0.85 |
| `cargos_eur_mwh` | Tolls, charges and taxes added to the market price | Depends on the access tariff |

## 8.4 Data Warehouse queries

```python
from cpd.warehouse import consultar
consultar("SELECT * FROM vw_precio_diario WHERE fecha >= '2026-01-01' ORDER BY fecha")
```

The full schema is in the [storage report](03_almacenamiento.md).

## 8.5 Dashboard

### Starting it

With the virtual environment activated and the data downloaded (installation manual, section 7.4):

```powershell
streamlit run app.py
```

It opens in the browser at `http://localhost:8501`. To close it, press Ctrl+C in the terminal.

### Step-by-step use

1. **Describe the data centre** at the top of the sidebar: choose a *reference size* (edge, enterprise or hyperscale) and adjust the IT power (for example 50 MW). The PUE (it takes the typical value for the chosen cooling: 1.50 with air, 1.08 with immersion; it can be adjusted), the load factor, the Tier and the cooling are in the collapsed block **Data centre technical details**.
2. **Choose the area** (communities or provinces; empty = all of Spain). In the collapsed block **Filters** are the minimum inhabitants of the municipality (0 by default, that is, no filter) and within 50 km, and "Mainland power system only".
   If the data centre has **requirements** (for example, a client that demands 60 % renewable energy, less than 2 ms to the internet exchange or low water use), set them in the collapsed block **Data centre requirements**: municipalities that do not meet them are excluded and the card says why. If no municipality meets everything at once, the dashboard does not break: it warns you and says how many municipalities each filter removes on its own, so you know which one to relax.
3. **The score weights are fixed**: those of the "large data centre" profile approved at Gate 2 (section 4.9). They cannot be changed from the dashboard (decision I22).
4. Scroll down to **02 · The best municipalities** and look at the table of the top 150. With the buttons you download those 150 or all municipalities as CSV.
5. In **03 · Cost simulator**, type or choose a municipality. You will see its score, the consumption and the energy cost of the first year (with the range between the low and high forecast prices; it is the same figure as the "Energy" item of the map card), its weight on the grid, its climate and the distance to the nearest motorway and airport. In "Compare with" add other municipalities to see them side by side. At the end, the chart of **national electricity demand over 10 years** shows the forecast with its interval and the same demand with the data centre added.
6. To change the **language** (Castellano, English or Català), use the selector at the very top of the sidebar: everything you have chosen is kept.

### How to interpret the results

- The **score** goes from 1 to 10 in half points and comes from a 0-100 score (visible in the simulator comparison, in the ranking CSV downloads and when hovering over the score on the card). It is relative: it compares each municipality with the rest of the candidates; it is not a probability of success.
- Look at the **rank range** as well as the rank: "between 458th and 641st" indicates where the municipality would end up if the weights changed a little. Two municipalities with the same score or with overlapping ranges cannot truly be told apart.
- The **similarity to the market** (0-100) says how much the municipality resembles those that already have a data centre, according to the validation machine learning model. It is not another score: it measures where the market is today. A high score with a low similarity can be an opportunity (a good site with no competition yet) or a warning (something the score does not see, such as grid capacity).
- The **Municipality context** block gives figures that are not part of the score but help to assess the site: 100-year flood zone (with a warning if it exceeds 5 % of the municipality), average humidity, maximum wind gust, registered unemployment, population aged 65 or over and income per person. Hover over each figure to see its source.
- If you choose a **zone**, the score is recalculated with its municipalities only: an 85 in Andalucía and an 85 in Madrid do not mean the same thing.
- The **transport** distances are straight-line from the municipality centroid, not by road. The real access to the plot should be checked.
- An **excluded** municipality does not appear in the ranking; the simulator indicates the reason.
- The **cost** is for energy only. It does not include the investment, staff or water.
- The score already takes into account fibre, the internet exchange point, the substation, relief, seismicity and water stress. Until AEMET is downloaded, the climate dimension has no data and its weight is distributed among the others.
- The **costs** are estimates with approximate assumptions: they serve to compare municipalities with each other, not as a budget.

### Map and costs

The section **01 · Explore the map** is the main entry point. The dashboard is a single page: the sections are reached by scrolling down. With the **Show real data centres** switch, the PeeringDB data centres are painted on top (pink dots); clicking one of them does not change the chosen municipality.

1. In the sidebar, choose a *reference size* (1 MW edge, 10 MW enterprise or 100 MW hyperscale): it fills in the power, the load factor, the Tier level and the cooling. You can change each one afterwards in **Data centre technical details**. In the **Costs** block choose whether the land is **bought** (it goes into CAPEX) or **rented** (it goes into OPEX), the useful life, the **power rental income** (€/kW/month, all-inclusive price per kW of IT sold; 0 = no income) to calculate the return on investment and, if you want to see the effect of a price crisis, tick the 2022-type scenario.
2. On the map choose how to colour it (overall score from 1 to 10 or the 0-100 score of one dimension, for example connectivity). The map shows all of Spain at once, with the Canary Islands in a box at the bottom left; you can zoom in, but not zoom out further or drag it outside Spain. The colour goes from red (least viable) to green (most viable), with the legend above the map; grey is a municipality excluded by the filters. If you have difficulty telling red and green apart, turn on **Colour-blind mode** next to the map controls: the map switches to a purple-to-yellow scale.
3. **Click a municipality** or search for it by name. Its card appears on the right: score from 1 to 10, rank, the similarity to the market with its reading, the dimension radar and the municipality context. **Below the map**, full width, its costs appear: CAPEX, first-year OPEX, lifetime cost and CO₂ with their range (from optimistic to pessimistic), the breakdown by item and the OPEX year by year, and below them the **return on investment** (ROI over the useful life and years to recover the CAPEX) and the data centre's **resources**: energy and water per year, staff, plot, racks and servers.
4. Read the **fit warnings**: they indicate, for example, that the 400 kV substation is far away for a large data centre or that there is water risk with evaporative cooling.
