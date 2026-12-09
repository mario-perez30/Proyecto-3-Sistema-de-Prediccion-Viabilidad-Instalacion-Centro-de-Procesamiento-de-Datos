> 🌐 [Castellano](../06_cuadro_mandos.md) · **English** · [Català](../ca/06_cuadro_mandos.md)

# 6. Dashboard report

## 6.1 Objective

The dashboard is the project's decision interface: it allows an expansion manager, with no technical knowledge, to enter the characteristics of the data centre, compare municipalities and see forecasts and costs with their uncertainty.

## 6.2 Users and questions

| User | Questions it must be able to answer |
|---|---|
| Management / expansion | Which municipalities are the best? How much will it cost to operate? When is the investment recovered? |
| Engineering | Is there enough power and water? How much will the data centre weigh on the grid? |
| Sustainability | Carbon footprint? Water and environmental risk? |

## 6.3 Structure

It is launched with `streamlit run app.py`. The calculation logic is in tested modules (`cpd.viabilidad`, `cpd.simulador`); the dashboard (`cpd.dashboard`) only presents.

**Sidebar (decision parameters)**

The essentials are always in view; the rest, in collapsed blocks with reasonable default values (decision I13).

At the very top there is a **language selector** (Castellano, English, Català) that translates the whole dashboard, with numbers in the format of each language (decision I14). When a cooling type or a reference size is chosen, the **PUE** changes to the typical one for that cooling (air 1.50; evaporative 1.25; adiabatic 1.30; immersion 1.08) and can then be adjusted by hand.

| Group | Controls | In view |
|---|---|---|
| Data centre to install | Reference size (edge, enterprise or hyperscale, which fills in power, load, Tier and cooling) and IT power (MW) | Yes |
| Zone | Communities and provinces (empty = all of Spain) | Yes |
| Data centre technical details | PUE, load factor, Tier level and cooling (air, evaporative, adiabatic or immersion) | Collapsed |
| Data centre requirements | Minimum renewables in the region, maximum latency to the internet exchange and maximum WUE; empty = no requirement. They exclude municipalities with their reason | Collapsed |
| Costs | Land bought or rented, useful life (5-30 years), power rental income (€/kW/month, for the ROI) and electricity crisis scenario | Collapsed |
| Filters | Minimum inhabitants of the municipality and within 50 km, and peninsular system only | Collapsed |
| Score weights | The seven dimensions (climate, energy, connectivity, talent, transport, land and water) and a button to restore the default weights. If any dimension has no data, this is indicated and its weight is distributed among the rest | Collapsed |

The **tolls and charges** are no longer requested: the map and the simulator use those of the cost model (€18/MWh), so they give the same figure (decision I16). The **colour-blind mode** is next to the map controls.

Any change instantly recalculates the score of the 8,132 municipalities.

**Page and sections**

The dashboard is a single page with an "Aurora" style (dark background with violet and cyan gradients, translucent glass cards; `src/cpd/estilo.py` and `.streamlit/config.toml`). At the top there is a **cover** with the title and three figures that count up (candidates, best score and municipalities with a data centre, calculated with the filters applied) and a **fixed navigation bar** with a link to each of the three sections. It is a tool for the end user: the quality of the models is not shown (it remains in `models/` and in the technical report, sections 4.7 and 4.13) and, of the energy forecasts, only the 10-year national demand remains, inside the simulator (decision I16). The sections appear with an animation when reached (Chrome and Edge; in other browsers they appear without animation) and all animations are disabled if the system asks to reduce motion.

| Section | Content | Data |
|---|---|---|
| 01 · Explore the map | Clickable municipality map (coloured by the 1-to-10 score or by the score of one dimension, with the "Show real data centres" switch that adds the PeeringDB data centres), search by name and municipality card: score, rank, dimension radar, CAPEX and OPEX with low-central-high range, breakdown by item, OPEX year by year, fit warnings, return on investment (ROI and years to recover it), energy and water per year and sizing (plot, racks, servers and staff) and municipality context (flood zone, humidity, maximum gust, registered unemployment, population aged 65+ and income; not part of the score) | `cpd.mapa`, `cpd.ficha_costes`, `cpd.costes`, `data/processed/mapa_municipios.geojson` |
| 02 · The best municipalities | Indicators (candidates, best municipality and validation with real data centres), ranking table with scores per dimension, stability against the weights ("Positions if the weights change", P5-P95, and "Top-10 prob.", from 500 randomly drawn combinations; section 4.9) and CSV download | `cpd.viabilidad`, PeeringDB |
| 03 · Cost simulator | Chosen municipality: score and rank, annual consumption, year-1 energy cost (central and range; it is the "Energy" item of the map card), carbon footprint, weight on the demand of its community and on the peak, climate, distance to the motorway and the airport, scores per dimension, comparison with other municipalities and national electricity demand over the next 10 years with and without the data centre | `cpd.simulador`, `cpd.ficha_costes`, `models/precio`, `models/punta`, `models/consumo` |

Connectivity has no section of its own: it is a dimension of the score and is seen on the map (colouring by that dimension), in the radar of the card and in the ranking table.

### Key indicators (KPIs)

| KPI | Calculation | Where |
|---|---|---|
| Score and rank | Multi-criteria analysis (see the analysis report, section 4.9) | Ranking and Simulator |
| Annual consumption of the data centre (GWh) | IT power × load factor × PUE corrected for the municipality's climate × 8,760 h | Map and Simulator |
| Year-1 energy cost (M€) | Energy item of the cost model: consumption × (forecast price + €18/MWh of tolls and charges); range with the low and high prices of the forecast | Map and Simulator |
| Weight of the data centre on its community's demand (%) | Data centre consumption / community demand over the last 12 months | Simulator |
| Weight of the data centre on the peak (%) | IT power × corrected PUE / maximum forecast peak of the first full year | Simulator |
| Weight of the data centre on national demand (%) | Data centre consumption / forecast national demand of the first full year (Holt-Winters, section 4.7) | Simulator |
| Carbon footprint (kt CO₂/year) | That of the cost model: grid consumption × national factor (0.12 t CO₂/MWh) corrected by the community's renewable share | Map and Simulator |
| Transport access (km) | Straight-line distance from the centroid to the nearest dual-carriageway exit and to the nearest airport with scheduled flights | Simulator |
| Ranking validation | Median percentile of the municipalities with real data centres and percentage in the top 25 %; only data centres within 25 km or less of a candidate count | Ranking |
| Similarity to the market (0-100) | Percentile, among the 8,132 municipalities, of the out-of-fold probability of the validation Random Forest (section 4.13); the card combines it with the score (decision I17) | Map and Ranking |
| Error of each model | MAE, RMSE, MAPE and MASE from backtesting | Outside the dashboard since I14: `models/*/metricas.json` and section 4.7 |
| CAPEX (M€) | Sum of building, electrical connection, land and, if requested, IT equipment and photovoltaics (section 4.12) | Map |
| Annual OPEX (M€) | Energy at the price forecast by Mario, water, staff, maintenance and others; with low-high range | Map |
| Total cost over the useful life and CO₂ | CAPEX plus the sum of each year's OPEX; CO₂ with the national factor corrected by the community's renewable share | Map |
| Fit warnings | Costly connection, distant 400 kV substation, water risk and seismic reinforcement | Map |
| ROI and payback | (Lifetime income − total cost) / CAPEX, and years until income minus OPEX covers the CAPEX. Annual income = €/kW/month × IT power × 12 × load factor | Map |
| Water and sizing | Water = IT energy × WUE of the cooling (corrected for climate); plot, building, racks, servers and staff according to the power and the cooling (section 4.12) | Map |

## 6.4 Status

Implemented and merged into `desarrollo` (PR #15; transport and search zone, PR #18); the map and cost sections are added in the integration of Arnau Higueras's work, and on 04-12-2026 it is redesigned as a single page with an "Aurora" style (decision I12). It has been tested without a browser with `streamlit.testing.AppTest` (no exceptions) and reviewed in the browser. If data is missing, the dashboard indicates which command to run (`python -m cpd descargar`).

Connectivity and water are already dimensions of the score. The map loads the GeoJSON only once and caches it per colour combination, so a click does not rebuild the 8,000 polygons. Pending: review the dashboard in the browser with the climate data downloaded, because today the climate dimension has no data.
