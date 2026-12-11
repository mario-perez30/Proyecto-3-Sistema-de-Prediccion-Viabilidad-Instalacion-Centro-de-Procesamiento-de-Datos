> 🌐 [Castellano](../04_analisis_datos.md) · **English** · [Català](../ca/04_analisis_datos.md)

# 4. Data analysis report

Exploratory analysis of electricity demand and price in Spain, and development and validation of the predictive models. The figures and numbers are regenerated with `python scripts/informe_analisis.py` (numerical summary in `docs/figuras/resumen_analisis.json`).

## 4.1 Data quality

Result of the ETL validation report (`data/processed/validacion_electricidad.json`), last run on 23-11-2026:

| Table | Rows | Period | Duplicates | Gaps | Out of range | Notes |
|---|---|---|---|---|---|---|
| Daily demand | 5,805 | 01-01-2011 → 22-11-2026 | 0 | 0 | 0 | Complete series |
| Monthly demand by autonomous community | 2,520 | 01-2015 → 08-2026 | 0 | 0 | 0 (2 nullified) | Melilla has no data in the API. Two **negative** values for Cantabria (Jul. and Aug. 2026) are an error in the source: the cleaning step nullifies them |
| Hourly price | 113,016 | 01-01-2014 → 22-11-2026 | 0 | 0 | 0 | The PVPC only exists since 01-06-2021 (new 2.0TD tariff): 64,991 earlier hours have no PVPC |
| Daily temperature (AEMET) | 5,803 | 01-01-2011 → 20-11-2026 | 0 | 0 | — | 18 stations (17.7 with a mean value per day). AEMET publishes with a delay of ~2 days; those days are filled with the normal temperature |

Incidents found and corrected during development, each with an associated automated test:

1. The API **adds the current day** (provisional and incomplete) even when asked up to yesterday. It is trimmed.
2. The API returns a permanent 502 error for Melilla. The ETL warns and carries on.
3. Negative regional demand in the source. It is nullified in the cleaning step and not loaded into the warehouse.
4. Since October 2025 the price has been quarter-hourly. It is aggregated to the hour.
5. AEMET limits queries to 6 months and to a few requests per minute (error 429). The client splits requests by half-year, asks for all 18 stations in a single query and waits longer after a 429. If the forecast for a community is missing, the weights of the others are rescaled.

## 4.2 Electricity demand

![Daily national electricity demand](../figuras/01_demanda_diaria.png)

| Year | 2011 | 2013 | 2015 | 2017 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TWh | 270.0 | 260.6 | 262.8 | 267.9 | 264.7 | 250.1 | 256.5 | 250.5 | 246.7 | 249.0 | 256.3 |

- **Trend**: national demand has been practically flat since 2011 (≈ 711 GWh/day on average), with a slight fall until 2023 due to energy efficiency and solar self-consumption, which does not go through the grid. 2025 marks a rebound (+2.9% over 2024), consistent with electrification and new loads such as data centres.
- **Events**: the 2020 lockdown lowered annual demand by 5.5%. The day of lowest demand in the whole series is **28-04-2025 (403 GWh)**, the day of the peninsular blackout. The maximum is 25-01-2011 (926 GWh), a cold wave.

![Seasonality of demand](../figuras/02_estacionalidad_demanda.png)

- **Double annual seasonality**: peaks in winter (heating) and summer (air conditioning) and troughs in spring and autumn.
- **Weekly seasonality**: at weekends demand drops by **13.2%** compared with working days. This is why the calendar (weekends, public holidays, bridge days) is essential in the model.

## 4.3 Electricity price

![Day-ahead market price](../figuras/03_precio_diario.png)

| Year | 2014 | 2016 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (to 19-11) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| €/MWh | 42.1 | 39.7 | 57.3 | 47.7 | 34.0 | 111.9 | 167.5 | 87.1 | 63.0 | 65.3 | 88.2 |

- **Three regimes**: stable between 35 and 60 €/MWh (2014-2020); the **gas crisis** (2021-2023), with a daily maximum of **545 €/MWh on 08-03-2022**; and a return to levels of 60-90 €/MWh with much more volatility since 2024.
- **Zero and negative prices**: 2,820 hours with a price ≤ 0 €/MWh, 90% of them since 2024 (784, 797 and 950 hours in 2024, 2025 and 2026) because of excess renewable output. Before that there were only isolated episodes (177 hours in the spring of 2014, with a lot of wind, and 112 in 2022-2023).
- 2026 shows a strong rise in the second half of the year (167 €/MWh on average in October).

![Hourly price profile](../figuras/04_perfil_horario_precio.png)

The **hourly profile has been inverted**. In 2018 the most expensive hour was at night and the difference between hours was small. In 2026 the price falls to about 25 €/MWh between 12:00 and 15:00 (solar's "duck curve") and exceeds 140 €/MWh at 20:00-21:00. For a data centre with constant consumption, this means that **on-site photovoltaic generation** or a long-term solar contract (PPA) covers exactly the cheap hours, and that the cost risk lies in the night-time hours.

## 4.4 Correlation between demand and price

![Demand versus price](../figuras/05_correlacion_demanda_precio.png)

| Period | Pearson correlation (daily demand, daily price) |
|---|---|
| 2014-2020 | 0.42 |
| 2021-2023 (crisis) | 0.19 |
| 2024-today | 0.39 |

There is a moderate positive correlation: on days of higher demand, more expensive plants (gas combined cycle) are needed. During the crisis the relationship almost disappears, because the price was dominated by the price of gas and not by demand. Conclusion for the model: demand explains only part of the price, and the most decisive variables (gas price, CO₂ price, wind and sun) are not in the current data. This is an **identified improvement** for future versions.

## 4.5 Territorial distribution

![Demand by autonomous community](../figuras/06_demanda_ccaa.png)

In 2025, **Cataluña (45.3 TWh), Andalucía (41.4 TWh), the Comunidad de Madrid (29.0 TWh) and the Comunitat Valenciana (27.8 TWh)** account for 56% of demand. They are also the areas with the most data centres in Spain (Madrid and Barcelona, according to PeeringDB). For viability, regional demand serves to measure the **relative weight** of a new data centre on the regional grid: a 50 MW data centre weighs far more in La Rioja (1.5 TWh) than in Cataluña.

## 4.6 Hourly demand and peak power

The electricity grid is not sized for daily energy but for the **peak**: the hour of maximum demand. To know whether there is "energy availability" for a data centre, you have to look at the peak. Since 2019 REE has published peninsular demand every 5 minutes: 68,969 hours.

| Table | Rows | Period | Gaps | Notes |
|---|---|---|---|---|
| Hourly peninsular demand | 68,969 | 01-01-2019 → 22-11-2026 | 223 hours | About 11 days on which the source has no readings from 03:00 to 21:00 (checked by requesting them one by one). They are not made up: the `vw_punta_diaria` view counts the hours of each day and the model interpolates those days. The blackout of 28-04-2025 (minimum of about 2,100 MW) is kept because it is real data |

![Daily curve and peak by season](../figuras/11_punta_perfil_y_estaciones.png)

- **The shape of the day changes with the season.** In winter the peak is at **20:00** (lighting and heating when people get home). In summer it is at **14:00**, with a plateau of 41-42 GW between 12:00 and 18:00 (air conditioning). In spring the curve is much lower.
- **The summer peak now exceeds the winter one.** Up to 2025 the annual maximum was usually in winter (record of 44,153 MW in 2021). In 2026 summer reached **45,772 MW on 23-07-2026 at 14:00**, and the five highest peaks in the series are from July and September 2026, all at 14:00.
- **Consequence for a data centre**: its cooling load is at its maximum precisely at the summer peak hours. In return, those same midday hours are the ones with the lowest price thanks to solar (section 4.3), so on-site photovoltaics reduce both the cost and the weight on the peak.

## 4.7 Predictive models

### Feature engineering

Applying the techniques from the *Advanced Feature Engineering* session, the short-term model uses the following variables, all computed only from information available before the day to be predicted:

| Group | Variables | Why |
|---|---|---|
| Calendar | Day of the week, month, day of the year, weekend, August, Christmas | Demand falls by ~15-20% at weekends and in August |
| Public holidays | National holiday and **bridge day** (working day between a holiday and a weekend) | Domain knowledge: a bridge day behaves almost like a holiday |
| Seasonality | 3 sine/cosine pairs with an annual period (Fourier) | They describe the winter-spring-summer cycle smoothly |
| Lags | Value from 1, 2, 7, 14 and 364 days earlier (price: also 28) | The most informative: how the recent past was and the same day of the previous year |
| Rolling windows | Mean, standard deviation, minimum and maximum over 7 and 28 days (price: also 90) | Recent level and volatility, smoothing the noise |
| Differences | Change with respect to the previous week | Captures the short-term trend |
| Events | Lockdown, gas crisis, Iberian exception, blackout | Anomalous periods that the model cannot deduce by itself |
| **Temperature** (consumption and peak) | Mean, maximum and minimum temperature; cold degree-days (base 15 °C) and heat degree-days (base 21 °C); mean of degree-days over the last 3 days; maximum of the previous day | Demand is U-shaped against temperature (see 4.7). The 3-day mean captures the **thermal inertia** of buildings during heat waves |

The windows are computed on the series shifted by one day to avoid **data leakage**: an automated test checks that the variable for day *t* never uses the value of *t*.

For demand the **logarithm** is modelled, which stabilises the variance and turns errors into relative ones. For the daily price it cannot be used, because since 2024 there have been days at 0 €/MWh and negative hours.

### Models

| Horizon | Model | Detail |
|---|---|---|
| Short term (days) | `HistGradientBoostingRegressor` (scikit-learn) | 600 trees, learning rate 0.05, 31 leaves, L2 regularisation. **Recursive prediction**: each predicted day feeds the lags of the next one. |
| Long term for consumption (months, 10 years) | Holt-Winters (statsmodels) | Level + **damped** trend + annual seasonality on the logarithm. The damping avoids extrapolating in a straight line for 10 years. |
| Long term for price (months, 10 years) | AR(1) with constant on the logarithm (statsmodels SARIMAX) | **Mean reversion**: after an extreme period, the forecast gradually returns to the historical mean and the interval stays bounded. |
| Baselines | Weekly naive (same day of the previous week), annual naive (same day of the previous year) and monthly naive (same month of the previous year) | A model is only useful if it improves on them. |

### Validation

**Walk-forward validation** is used, which respects the time order:

- **Short term**: 12 consecutive cut-offs. At each one the model is trained on all the previous history and the following 30 days are predicted recursively, which covers the whole last year.
- **Long term**: 3 cut-offs 6 months apart, predicting 24 months at each.

Metrics: MAE, RMSE, MAPE (only with values far from zero), R² and **MASE**, which is the MAE divided by that of the weekly naive model over the whole history: a value below 1 indicates that the model improves on it.

**Confidence intervals.** In the short term, the 90% interval is calibrated with the 5% and 95% quantiles of the real backtesting error at each step of the horizon (day 1, day 2…). It thus reflects how wrong the model really is and widens with the horizon. In the long term, for consumption 1,000 trajectories of the Holt-Winters model are simulated; for price the analytical interval of the AR(1) model is used.

### Results: consumption

**Temperature.** The error analysis of the first model showed that it failed mainly in summer: a MAPE of 5.6% in September against 1.9% in October, with the worst days being 4 to 8 September 2026, a heat wave. That is why AEMET temperature was added: one station per autonomous community, weighted by the electricity demand of each community.

![Temperature and demand](../figuras/10_temperatura_demanda.png)

Working-day demand has a **U shape** against the weighted mean temperature: it is at its minimum around **18 °C (658 GWh/day)** and rises with cold (heating) and, even more, with heat (air conditioning): **817 GWh/day at 28 °C, 24% more**.

To predict, the **future** temperature is needed, and it is not known. Four ways of using it are compared:

| Model | Temperature on the days to predict | MAPE days 1-7 | MAPE days 8-30 |
|---|---|---|---|
| No temperature | — | 2.51% | 3.99% |
| Normal temperature | The historical mean for that date (climatology) | 2.99% | 3.44% |
| **7-day forecast (chosen)** | **The AEMET forecast for the first 7 days and the normal one afterwards** | **1.82%** | **3.28%** |
| Actual temperature | The observed one (only as a theoretical maximum; in practice it is not known) | 1.82% | 2.47% |

In the backtesting, the "forecast" for the first 7 days is the observed temperature. This is an optimistic approximation, because the errors of the AEMET forecast at 1-3 days are 1-2 °C. In production the real forecast is used, which the ETL downloads every day (`prevision_temperatura.parquet`). Using the normal temperature from the first day makes days 1-7 worse: when the weather is abnormal, the normal temperature misleads the model more than using none at all.

**Short term** (12 cut-offs of 30 days, from 28-11-2025 to 22-11-2026, 360 days predicted):

| Model | MAE (MWh/day) | RMSE (MWh/day) | MAPE | MASE |
|---|---|---|---|---|
| **Gradient boosting with temperature (7-day forecast)** | **21,395** | **28,265** | **2.94%** | **0.71** |
| Gradient boosting without temperature | 26,623 | 33,949 | 3.65% | 0.88 |
| Gradient boosting with normal temperature | 24,182 | 30,505 | 3.34% | 0.80 |
| Gradient boosting with actual temperature (theoretical maximum) | 16,490 | 21,147 | 2.32% | 0.55 |
| Weekly naive | 41,252 | 56,690 | 5.69% | 1.37 |
| Annual naive | 35,762 | 49,544 | 4.89% | 1.18 |

With temperature, the model **reduces the error by 19%** compared with the same model without it, by 48% compared with the weekly naive and by 40% compared with the annual naive. There is still room up to the 2.32% of the perfect forecast, which could be exploited with weather forecasts beyond 7 days.

![Consumption backtesting](../figuras/07_backtesting_consumo.png)

**Long term** (3 cut-offs of 24 months):

| Model | MAE (MWh/month) | MAPE | MASE |
|---|---|---|---|
| **Damped Holt-Winters** | **610,594** | **2.78%** | **0.89** |
| Annual naive | 722,125 | 3.32% | 1.05 |

![10-year consumption forecast](../figuras/08_prevision_consumo.png)

**Forecast**: national demand stabilises at around **265 TWh/year** (central scenario), with a 90% interval that widens from 245-285 TWh in 2027 to 213-330 TWh in 2035. The statistical model does not incorporate future structural changes (electric vehicles, heat pumps, hydrogen, new data centres), which would push demand towards the upper part of the interval. This is why the simulator allows the consumption of a specific data centre to be added on top of this base (`consumo.anadir_cpd`).

### Results: peak power

Target: the **hourly peak** of each day (the largest of the 24 hourly means, in MW), the same definition used by the official REE forecast. The generic models with temperature are used and, in the long term, the maximum peak of each month.

**Short term** (12 cut-offs of 30 days):

| Model | MAPE days 1-7 | MAPE days 8-30 | Total MAPE | MAE (MW) |
|---|---|---|---|---|
| **Temperature on days 1-7 and none afterwards (chosen)** | **2.78%** | **5.92%** | **5.19%** | **1,978** |
| No temperature | 3.90% | 5.92% | 5.45% | 2,078 |
| 7-day forecast temperature and normal afterwards | 2.78% | 6.87% | 5.91% | 2,253 |
| Actual temperature (theoretical maximum) | 2.78% | 4.96% | 4.45% | 1,668 |
| Weekly naive | 4.04% | 6.26% | 5.74% | 2,115 |
| Annual naive | 8.00% | 7.39% | 7.53% | 2,863 |

Unlike daily energy, for the peak **using the normal temperature from day 8 onwards makes the model worse**. The peak depends so much on heat that, in an anomalous summer such as 2026, assuming normal weather underestimates it (bias of −4.8%; the worst errors are the September heat wave). Keeping the temperature anomaly of the last week for a few days was tried, but it improved the peak little and worsened consumption. The solution chosen is a **per-horizon model** (`ModeloPorHorizonte`): the model with temperature for the first 7 days and the model without temperature afterwards, which keeps in its lags whether the period is being anomalous.

![Peak backtesting](../figuras/07_backtesting_punta.png)

**1-day comparison with the official REE forecast** (last 60 days):

| Forecast | MAE (MW) | MAPE |
|---|---|---|
| Official REE forecast | 265 | 0.78% |
| Own model (with the day's temperature) | 700 | 2.04% |

At 1 day, the REE forecast is clearly better: it uses information that is not public, such as the hourly weather forecast or real-time demand. The own model does not compete at that horizon. Its value lies in the horizons that REE does not publish (30 days and 10 years), which are the ones that matter for deciding the location of a data centre.

**Long term** (3 cut-offs of 24 months): Holt-Winters MAPE 5.18% against 5.55% for the annual naive.

![10-year peak forecast](../figuras/08_prevision_punta.png)

The forecast places the annual peak at about **47 GW** from 2027, with a 90% interval that widens to 35-64 GW in 2035. It should be taken with caution: with only 7 years of history, the model extrapolates the jump of 2026. If that jump is structural (more frequent heat, electrification, new data centres), records would be set every summer; if it was an exceptional year, the peak will return to 41-44 GW.

### Results: price

**Short term** (12 cut-offs of 30 days):

| Model | MAE (€/MWh) | RMSE (€/MWh) | R² | MASE |
|---|---|---|---|---|
| **Gradient boosting** | **29.0** | **37.5** | **0.53** | 1.83 |
| Weekly naive | 30.7 | 42.3 | 0.40 | 1.93 |
| Annual naive | 52.3 | 65.9 | -0.46 | 3.29 |

Gradient boosting improves on both baseline models, above all in RMSE (-11%), that is, in the large errors. The improvement is much smaller than for demand: the daily price depends on wind, sun and gas, which the model does not know. The MASE is greater than 1 because the last year has been much more volatile than the historical average used to compute the scale, and in that year the baseline models also fail more.

![Price backtesting](../figuras/07_backtesting_precio.png)

**Long term** (3 cut-offs of 24 months):

| Model | MAE (€/MWh) | RMSE (€/MWh) |
|---|---|---|
| AR(1) mean reversion (chosen) | 31.6 | 40.2 |
| Damped Holt-Winters (discarded) | 35.7 | 44.7 |
| Annual naive | 29.0 | 35.5 |

No statistical model predicts the price well at 24 months: the validation periods (2023-2026) include the exit from the gas crisis and the rise of 2026. Holt-Winters was discarded because, besides being worse, its 10-year interval ranged from 3 to over 7,000 €/MWh. The **mean reversion** model is chosen, which makes economic sense (extreme prices tend to return to their mean) and gives a bounded interval. Although the annual naive has less error at 24 months, it is no use at 10 years: it would repeat the last year indefinitely.

![10-year price forecast](../figuras/08_prevision_precio.png)

| Year | 2027 | 2028 | 2029 | 2030-2036 |
|---|---|---|---|---|
| Central (€/MWh) | 82.2 | 62.3 | 59.9 | 59.5 |
| 90% interval | 34-198 | 24-160 | 23-154 | 23-153 |

## 4.8 Application to the data centre: energy cost and weight on the peak

Example scenario: data centre of **50 MW of IT power**, PUE 1.3 and load factor of 75%.

- Consumption: 50 × 0.75 × 1.3 × 8,760 h = **427 GWh/year**, **0.16%** of the forecast national demand.
- Energy cost (market price only, without tolls or charges):

| Year | Optimistic | Central | Pessimistic |
|---|---|---|---|
| 2027 | €14.6 M | **€35.1 M** | €84.4 M |
| 2028 | €10.4 M | **€26.7 M** | €68.6 M |
| From 2030 onwards | €9.9 M | **€25.4 M** | €65.3 M |

![Annual energy cost of the data centre](../figuras/09_coste_cpd_ejemplo.png)

**Weight on the peak.** At the peak hour the data centre has to be assumed at full power: 50 MW × 1.3 = **65 MW**, **0.14%** of the forecast peak of 47 GW (`punta.peso_en_punta`). At national level this is small, but distribution networks and connection nodes have capacities of tens or hundreds of MW. This is why real availability will be decided by the access capacity of the node near each municipality, which will be integrated into the viability score.

The range between scenarios (from 10 to 65 M€ a year) shows that **the price of energy is the main economic risk** of the data centre. Recommendations that follow from the analysis:

1. Secure part of the supply with **long-term contracts (PPA)** to reduce exposure to the pessimistic scenario.
2. Install **on-site photovoltaics**: it covers the midday hours, which are already the cheapest, so its value lies in reducing grid consumption rather than in price arbitrage.
3. Improve the **PUE**: going from 1.3 to 1.2 saves 7.7% of the bill (about €2 M/year in the central scenario).

## 4.9 Viability score by municipality

### Territorial data

| Table | Source | Content |
|---|---|---|
| Municipalities | INE (2026 register and 2025 and 2015 census) + Eurostat GISCO (LAU 2024) | 8,132 municipalities and 49,114,494 inhabitants; population, 10-year growth, area, density and centroid. All with coordinates inside Spain; 15 without 2015 population because they were created later |
| Municipal climate | AEMET, daily data 2023-2025 from all stations | 831 valid stations (≥ 80% of days) out of 926. Each municipality gets the nearest one: 12 km on average, 41 km at most. Examples: Córdoba has 84 days a year ≥ 35 °C and 841 degree-days; Lugo, 5 days and 83 degree-days |
| Transport | OpenStreetMap + OurAirports | 9,968 motorway exits and 42 airports. Median of the 8,132 municipalities: 9.1 km to the exit and 55.2 km to the airport; among the candidates, 2.9 km and 32 km |
| Existing data centres | PeeringDB | 69 data centres with coordinates (21 in Madrid city, 6 in Barcelona…), used only to **validate** |
| Connectivity, power grid, terrain, seismicity, water and data by community | SETID, PeeringDB, OpenStreetMap, Copernicus, BOE, WRI Aqueduct, REE, INE and MIVAU | New variables for each dimension (next table and sections 4.11 to 4.13); origin in [report 2](02_origen_datos.md) |

### Method: multi-criteria analysis

1. For each municipality the variables are computed according to the data centre to be installed (by default, 50 MW IT, PUE 1.3 and 75% load).
2. **Exclusions**: municipalities with fewer than 5,000 inhabitants (no industrial land, services or access for a large data centre) or with fewer than 100,000 inhabitants within 50 km (no technical staff). These are two separate filters and both can be changed in the dashboard (set to 0 they are disabled); the exclusion reason says which one is not met. Optionally, islands, Ceuta and Melilla. **1,293 candidates** remain.
   **Missing data**: a variable without data does not exclude the municipality but scores the **neutral score of 50** (the centre of the scale, neither rewarding nor penalising), and the `variables_sin_dato` column records it. It affects 16 municipalities: 15 created less than 10 years ago, with no population growth, and Melilla, whose demand REE does not publish. They used to be excluded for "incomplete data"; now a municipality is only excluded if population is missing, without which the filters cannot be applied.
   If a **zone** is chosen (communities or provinces), municipalities outside it are also excluded.
3. Each variable is normalised from 0 to 100 among the candidates (min-max clipped at the 2nd and 98th percentiles), except those with an **absolute scale** `(best, worst)`: those for water and for the data centre's consumption relative to the demand of its community, which have physical meaning, are scored against those two fixed extremes and not against the rest of the candidates (section 4.11). For consumption the scale runs from 0% (score 100) to 25% or more of regional demand (score 0); this way the score changes with the data centre's power, which min-max prevented. With a zone chosen, the scale is computed only within it: the score answers "which is the best municipality in this zone?" and **cannot be compared with that of another zone**.
4. The variables are aggregated into dimensions and the dimensions, with their weights, into the overall score. Dimensions without data are excluded and the others are rescaled.

| Dimension | Variables (internal weight) | Weight |
|---|---|---|
| Climate | Cooling degree-days (50%), days ≥ 35 °C (30%), absolute maximum (20%) | 20% |
| Energy | Data centre consumption relative to the demand of its community, with absolute scale 0-25% (24%), peninsular system (16%), distance to a 220 kV substation (25%) and to a 400 kV one (15%), both on a logarithmic scale, and renewable share of the community (20%) | 10% |
| Connectivity | Distance to the internet exchange point, on a logarithmic scale (50%); 1 Gbps coverage (30%); FTTH fibre coverage (20%) | 20% |
| Talent | Population within 50 km, on a logarithmic scale (58%); 10-year growth (25%); share with higher education in the community (17%) | 25% |
| Transport | Distance to the motorway exit, on a logarithmic scale (52%); to the airport with scheduled flights (35%); to the port, on a logarithmic scale (13%) | 15% |
| Land | Proximity to a peri-urban density of 1,000 inhabitants/km² (40%); % of flat terrain (30%); NCSR-02 seismicity (20%); % of industrial land (10%) | 5% |
| Water | Current water stress (35%) and for 2050 (15%), drought risk (30%), interannual (10%) and seasonal (10%) variability, WRI Aqueduct; all five with an absolute scale (section 4.11) | 5% |

The weights between dimensions are Mario's and do not change: Arnau's variables enter **as criteria within their dimensions** (`CRITERIOS` in `src/cpd/viabilidad.py`). In energy and land, Mario's variables keep their proportion and come to weigh 40% of the dimension. If a territorial table has not yet been generated, its criteria are ignored and the dimension is computed with the rest; if an entire dimension has no data, it is excluded and the others are rescaled.

With all tables generated (AEMET climate included) no dimension is left pending, so the **effective weight coincides with the nominal one**: climate 20%, energy 10%, connectivity 20%, talent 25%, transport 15%, land 5% and water 5% (`models/viabilidad/resumen.json`).

### Accessibility by transport

This is not a predictive model: they are two measured distances that enter the score as one more dimension.

- **Road (60%)**: construction, heavy equipment, spare parts and technicians arrive by road. The distance to the **exit** is measured and not to the road, because a motorway that crosses a municipality without an exit gives it no access. The scale is logarithmic: going from 1 to 5 km matters more than going from 40 to 44 km.
- **Airport (40%)**: it eases the arrival of specialised staff and customers.

Limitations:

- The distances are **in a straight line** from the **centroid** of the municipality: they are not road kilometres or travel time. In very large municipalities, the centroid may be far from the urban centre and its access points.
- On the islands, Ceuta and Melilla, the nearest point may be across the sea (Melilla, 162 km from an exit).
- Only links tagged as `motorway_junction` in OpenStreetMap count; some may be missing.
- Rail is not included. The nearest port enters with 13% of the dimension (section 4.11).

### Validation with existing data centres

If the score makes sense, the municipalities where the market has already built data centres should score well. Each of the 69 PeeringDB data centres is assigned to the nearest candidate municipality and its percentile is looked at. Data centres more than 25 km from any candidate do not count; with the whole of Spain all 69 count:

| Version | Median percentile | In the top 25% | In the top 10% | Comment |
|---|---|---|---|---|
| First | 24 | 0% | — | It rewarded remote mountain villages: Capileira, in Sierra Nevada, came 2nd |
| Second, without transport | 77.4 | 52.2% | 5.8% | Changes explained below |
| With transport (weight 0.10), leaving the other weights untouched | 80.3 | 55.1% | 17.4% | Effect of adding transport alone |
| **Current: transport at 15% and revised weights** | **81.3** | **59.4%** | **21.7%** | Climate, energy and talent each drop 5 points so that the weights add up to 100% |

The changes between the first version and the second make sense on their own, not just because they improve the result:

- the minimum of 5,000 inhabitants per municipality;
- more weight on talent, which measures proximity to a metropolitan area (staff, customers and fibre);
- land values a **peri-urban** density (industrial estates) and not "the less dense, the better";
- less weight on energy, which barely distinguishes between peninsular municipalities;
- the scale is computed only among candidates.

**How to read this improvement.** The current weights were chosen by comparing seven combinations with transport on **the same 69 data centres** used for validation, so it is not an independent test: the figures may be optimistic. Moreover, the 69 data centres are spread over only 37 municipalities, and those sharing a municipality count several times. The combination with the highest median percentile (84.1) was not chosen, because it left energy at only 5%. The weights are presented as configurable, not as truth.

**Within a zone, validation may be weaker.** When choosing only the Comunidad de Madrid (31 data centres), the median percentile drops to 57.8 and only 35.5% are in the top 25%: the score distinguishes less well between municipalities of the same metropolitan area. Factors that the score does not capture may weigh there, such as the land actually available and grid capacity at the nodes. In Cataluña (12 data centres) the percentile is 81.5 and in Andalucía (4 data centres), 80.3, but these are too few cases to draw conclusions.

![Viability map](../figuras/12_mapa_viabilidad.png)

### Result after integration (50 MW data centre, all seven dimensions)

With all seven dimensions, the new variables, the water score with an absolute scale (section 4.11) and the stability analysis (`python -m cpd puntuar`, `models/viabilidad/puntuacion_municipios.csv`):

| Rank | Municipality | Province | Score | Climate | Connectivity | Water | Top-10 prob. |
|---|---|---|---|---|---|---|---|
| 1 | **Tres Cantos** | Madrid | 82.1 | 65.4 | 97.2 | 34.2 | 99% |
| 2 | Abrera | Barcelona | 79.3 | 82.5 | 89.6 | 58.7 | 92% |
| 3 | Sant Adrià de Besòs | Barcelona | 79.1 | 68.0 | 99.1 | 48.8 | 95% |
| 4 | El Prat de Llobregat | Barcelona | 78.8 | 68.5 | 99.4 | 58.7 | 85.2% |
| 5 | Sant Boi de Llobregat | Barcelona | 78.6 | 68.5 | 99.3 | 58.7 | 85.8% |
| 6 | Cornellà de Llobregat | Barcelona | 78.5 | 68.5 | 99.9 | 58.7 | 85% |
| 7 | L'Hospitalet de Llobregat | Barcelona | 78.4 | 63.3 | 100.0 | 58.7 | 84% |
| 8 | Colmenar Viejo | Madrid | 77.9 | 65.8 | 91.6 | 34.2 | 56.4% |
| 9 | Sant Joan Despí | Barcelona | 77.6 | 61.7 | 99.2 | 58.7 | 48.4% |
| 9 | Viladecans | Barcelona | 77.6 | 68.5 | 97.1 | 40.2 | 46.4% |

**Validation with the 69 PeeringDB data centres** (`models/viabilidad/resumen.json`): counted per data centre, the median percentile was **91.0** (previously 81.3), with **75.4%** in the top 25%. Since 03-12-2026 **each municipality is counted once** (37 municipalities), because counting per data centre Madrid weighed as many times as it has data centres: median percentile **88.7**, **64.9%** in the top 25% and **48.6%** in the top 10%. Validation with an interval and a population baseline is in section 4.15. Connectivity (distance to the exchange point and fibre) is what brings the score closest to the real data centres: the municipalities of the Llobregat, next to the Barcelona exchange point, rise to the top places. **It is not an independent validation**: the weights between dimensions were chosen with these same data centres and the internal weights of the new variables are our own judgement; the independent validation is the one in section 4.13.

Other municipalities: Colmenar Viejo 8th, Guadarrama 12th, Barcelona 35th, Alcobendas 46th, Madrid 90th and Sevilla 836th. Water penalises the centre of the peninsula (Madrid and Tres Cantos, 34.2 out of 100), but no longer sinks it to 0 and only weighs 5%.

#### Stability of the ranking under the weights

The weights between dimensions are a choice, not a truth, so we measure how much the ranking moves if they change. `src/cpd/estabilidad.py` draws **500 weight combinations** around the official ones (Dirichlet distribution with concentration 40: a weight of 20% varies by about ±6 points in one standard deviation) and recomputes the rank of each candidate. Outputs: `models/viabilidad/estabilidad_ranking.csv` (5th, 50th and 95th percentiles of the rank, probability of top 10 and of top 50) and the `estabilidad_ranking` key of `resumen.json`. The dashboard showed these two columns (**"Positions if the weights change"**, P5-P95, and **"Top-10 prob."**) until decision I22 fixed the weights; the analysis remains here and in the command line.

- **8 of the top 10** stay in the top 10 in more than half of the combinations; the average top 10 probability of the 10 official ones is 77.7%.
- **Tres Cantos** is the most robust: top 10 in 99% of the combinations (rank between 1 and 3 at P5-P95).
- The **Llobregat** is solid (84-95%); Colmenar Viejo, Sant Joan Despí and Viladecans are on the edge (46-56%).
- The median P5-P95 **range** of the top 50 is 42 ranks: the top 50 is a group of good candidates, not a fixed order. Guadarrama, 12th, can go from 2nd to 75th (top 10 in 33%).

The prudent reading is to cite **groups** (north of Madrid and the Llobregat) and not a single "best" municipality.

### Result of the pre-integration version (reference)

Mario's version, **without connectivity, water or the new variables**; it is kept for comparison.

| Rank | Municipality | Province | Score |
|---|---|---|---|
| 1 | **Tres Cantos** | Madrid | 87.0 |
| 2 | Guadarrama | Madrid | 85.4 |
| 3 | Abrera | Barcelona | 84.6 |
| 4 | Vacarisses | Barcelona | 84.5 |
| 5 | Colmenar Viejo | Madrid | 83.9 |
| 6 | Sant Pol de Mar | Barcelona | 83.0 |
| 7 | Viladecavalls | Barcelona | 82.9 |
| 8 | Becerril de la Sierra | Madrid | 82.3 |
| 8 | Esparreguera | Barcelona | 82.3 |
| 10 | Sant Vicenç de Montalt | Barcelona | 82.0 |

The best municipalities are in the **north of Madrid** and the **surroundings of Barcelona**. Transport and the new weights change the order. **Tres Cantos**, one of the real data centre hubs of Madrid, moves from 10th to 1st: it is 0.2 km from a motorway exit and 18 km from Barajas. Some mountain municipalities fall: Becerril de la Sierra (10.3 km from an exit) goes from 1st to 8th, and Cercedilla, from 3rd to 47th. The big cities have good transport, but remain far from the top places: Barcelona, 175th; Madrid city, 242nd; and Sevilla, 935th, with a climate score of 0.6 out of 100.

**Change after integration:** **connectivity** (exchange points, fibre and latency to customers) now enters with a weight of 20% and **water** with 5%, without changing the weights between dimensions. As expected, the position of the real data centres improves: the median percentile, counted per data centre, goes from 81.3 to 91.0 (previous section).

## 4.10 Conclusions and limitations

| Conclusion | Evidence |
|---|---|
| Demand is highly predictable in the short term | MAPE of 2.94% at 30 days (1.82% in the first week), 48% better than the naive model |
| With the available factors, the best locations for a large data centre are on the well-connected periphery of Madrid and Barcelona | Multi-criteria score checked against real data centres (median percentile 88.7 per municipality; the weights between dimensions were adjusted on those same data centres). With the data centres not used for fitting it does not beat the municipality's population (section 4.15) |
| The system peak is now a summer one and is growing | Record of 45,772 MW on 23-07-2026 at 14:00; in 2026 the summer peak exceeds the winter one |
| The peak is predictable at 1 week but difficult at 30 days | MAPE of 2.78% on days 1-7 and 5.92% on days 8-30; at 1 day, REE is the benchmark (0.78%) |
| Temperature is the main external factor for demand | U shape with a minimum at 18 °C; +24% at 28 °C; −19% error when it is included |
| National demand is stable; growth will come from new loads | Flat series 2011-2025 and forecast of about 265 TWh/year |
| The price is hard to predict and very volatile | Small improvement over the naive model; 2021-2023 crisis and 2026 rise |
| The hourly price profile has changed because of solar | Trough of 25 €/MWh at midday in 2026 |
| The energy cost of a large data centre is tens of M€ a year with great uncertainty | €25 M central (10-65 M€) for 50 MW |

**Limitations and planned improvements**:

- Add as variables the gas price (MIBGAS), CO₂ allowances and the REE wind and solar production forecast to improve the price model.
- Try weather forecasts beyond 7 days (AEMET publishes trends) to get closer to the 2.32% theoretical maximum.
- Go down to municipal level: demand by municipality is not openly public. Regional demand and the grid access capacity at the nodes (REE) will be used for the energy factor of the viability score.
- Include tolls, charges and taxes of the high-voltage access tariff in the cost (`cargos_eur_mwh`).

## 4.11 Territorial indicators from the integration

New variables per municipality (8,132, no nulls) that feed the dimensions of the score and the costs. The figures come from `data/processed/*.parquet`.

| Dimension | Variable | Median | Minimum | Maximum | Reading |
|---|---|---|---|---|---|
| Connectivity | FTTH coverage (fraction) | 0.92 | 0 | 1 | 877 municipalities with less than half of households with fibre: they are rural |
| Connectivity | 1 Gbps coverage (fraction) | 0.90 | 0 | 1 | Half of the municipalities exceed 90% |
| Connectivity | Distance to the IXP (km) | 180.4 | 0.5 | 1,929 | 683 municipalities within 50 km of an exchange point; the maxima are the Canary Islands |
| Energy | Distance to a ≥ 220 kV substation (km) | 16.1 | 0.04 | 226.9 | 2,445 municipalities within 10 km |
| Energy | Distance to a ≥ 400 kV substation (km) | 27.0 | 0.2 | 1,483 | 5,822 municipalities within 40 km |
| Transport | Distance to the port (km) | 141.9 | 2.0 | 377.7 | Only counts if the data centre depends on submarine cables or maritime logistics |
| Land | Industrial land (% of the municipal area) | 0 | 0 | 53.9 | 3,998 municipalities with some industrial land in OpenStreetMap |
| Land | Mean slope (%) | 7.6 | 0.07 | 53.4 | 1,817 municipalities with at least 80% of flat terrain (< 5%) |
| Land | Basic seismic acceleration (g) | 0 | 0 | 0.25 | 2,608 municipalities are listed in annex 1 of the NCSR-02; 5,524 are 0 g |
| Water | Current water stress (`bws_score`, 0-5) | 3.7 | 0 | 5 | 3,358 municipalities in the highest category; it saturates at 5 |
| Water | Water stress in 2050 (0-5) | 4.6 | 0 | 5 | Rises in the *business as usual* scenario |
| Water | Current stress index, uncapped | 3.7 | 0 | 7.6 | Distinguishes the municipalities that the 0-5 scale ties at the maximum |
| Water | Stress index in 2050, uncapped | 4.6 | 0 | 7.6 | Same index with the 2050 scenario |
| Water | Drought risk (0-5) | 3.1 | 1.8 | 3.6 | Little dispersion between municipalities |
| Water | Interannual variability (0-5) | 2.3 | 1.5 | 5 | |
| Water | Seasonal variability (0-5) | 1.5 | 0.6 | 2.7 | |

Points to bear in mind when interpreting them:

- **The Canary Islands distort the distances to peninsular infrastructure** (exchange point, 400 kV substation): their municipalities are more than 1,000 km away. The score uses a logarithmic scale and percentile limits so that they do not crush the rest, but any correlation that does not separate out the islands is misleading.
- **Variables by community** (renewables, salary, higher education): they have only 19 distinct values, so they identify the region rather than the municipality. They are used in the score, but they should not be over-interpreted.
- **Redundancies**: current water stress and that of 2050 (and, less strongly, the other Aqueduct signals), and FTTH and 1 Gbps coverage, measure almost the same thing. They count the same signal twice within their dimension; this is why the second criterion has less weight.
- **Seismicity**: most municipalities are 0 g (they are not in the annex), so the variable mainly distinguishes between "listed" and "not listed".
- The distances are in a straight line from the centroid of the municipality.

### Water score: from saturation to an absolute scale

The first version gave **0 to 415 of the 1,293 candidates (32%)**, including Madrid, Tres Cantos and Alcobendas. There were three causes:

1. Aqueduct's `bws_score` **saturates at 5** from an abstraction/resource ratio of 1.6: 1,783 municipalities tie at the maximum.
2. The score normalises among candidates (min-max), so the worst gets 0 and **all those tied at the maximum scored 0**.
3. There was **a single signal** (the stress of the sub-basin): the aggregated alternatives from Aqueduct correlate 0.96-0.99 with it, so they added no new information.

Solution (`src/cpd/etl/agua.py` and `src/cpd/viabilidad.py`):

- **Uncapped stress index**, `estres_hidrico_indice = 1 + log2(ratio / 0.1)`, with the same logarithmic scale as Aqueduct (1 = 10% of the resource, 4 = 80%, 5 = 160%…; 0 below 5%). It is computed for the present (`bws_raw`) and for 2050 (`bau50_ws_x_r`). In Spain it ranges from 0 to 7.6 (median 3.7).
- **Three new indicators** from Aqueduct (0-5): drought risk (`drr_score`), interannual variability (`iav_score`) and seasonal variability (`sev_score`).
- `Criterio` now supports an **absolute scale** `(best, worst)`: the score is computed against those two fixed extremes and not against the other candidates. It is suitable for variables with physical meaning, where "how much stress" matters more than "more or less than the neighbour".

| Water criterion | Weight in the dimension | Absolute scale (best-worst) |
|---|---|---|
| Current water stress (index) | 35% | 0-8 |
| Water stress in 2050 (index) | 15% | 0-8 |
| Drought risk | 30% | 0-5 |
| Interannual variability | 10% | 0-5 |
| Seasonal variability | 10% | 0-5 |

**Result** (`models/viabilidad/puntuacion_municipios.csv`): the water score of the candidates ranges from 19.3 to 82.5 (median 48.6) and **there is no longer any 0**.

| Municipality | Water score | Before |
|---|---|---|
| Madrid | 34.2 | 0 |
| Tres Cantos | 34.2 | 0 |
| Barcelona | 48.8 | — |
| Sevilla | 38.4 | — |
| Murcia | 26.9 (abstracts 756% of its resource) | — |
| Zaragoza | 63.9 | — |
| Bilbao | 66.0 | — |
| Lugo | 67.3 | — |

**Limitation.** Aqueduct measures the stress of the **sub-basin in which the municipality lies**. Large cities are supplied from reservoirs in other sub-basins (Canal de Isabel II for Madrid, Ter-Llobregat for Barcelona), so local stress **exaggerates the supply risk** in those cases. The absolute scale and the 5% weight of the dimension limit the effect, but do not eliminate it.

Each ETL has been verified with synthetic tests (`tests/etl/test_<módulo>.py`).

**Correlations** (Spearman, 7,975 peninsular municipalities, without islands, Ceuta or Melilla so that distances are not dominated by the sea). No pair of indicators from different dimensions exceeds |ρ| = 0.41, so the dimensions do not duplicate each other:

| Pair of indicators | ρ |
|---|---|
| Distance to 220 kV substation – distance to motorway exit | 0.41 |
| 1 Gbps coverage – population | 0.40 |
| Population – distance to motorway exit | −0.38 |
| Cooling degree-days – population | 0.36 |
| Distance to 220 kV substation – population | −0.33 |
| Cooling degree-days – water stress | 0.32 |

The strong redundancies are **within** each dimension (FTTH and 1 Gbps coverage; current and 2050 water stress), where the weight is shared out. The comparison of municipalities with data centres against the rest is in section 4.13 (SHAP and contrast).

## 4.12 M2 cost model: CAPEX and OPEX by municipality

### Objective and decision

Estimate for each municipality how much it would cost to **build (CAPEX)** and **operate (OPEX)** a data centre, with a low, central and high range. Code: `src/cpd/costes/`; outputs in `models/costes/`; launched with `python -m cpd costes`.

| Alternative | Chosen? | Reason |
|---|---|---|
| Supervised ML to predict cost | No | There is no public data on real data centre costs to train on; with few announced projects, without breakdown or a homogeneous year, a model would learn noise |
| **Parametric *bottom-up* model** | **Yes** | Each item is an explicit formula based on power, cooling and the municipality's indicators: it is transparent and explains *why* a municipality costs more |
| Fixed cost per MW | No | It would give the same price in every municipality and would use no territorial indicator. It is kept as the CAPEX base on which the factors act |

There is no training: the assumptions are named constants in `src/cpd/costes/supuestos.py`, each with its unit and type of source. Most are **orders of magnitude** from types of source (consultancy indices, Uptime Institute, grid regulation) and must be checked before being used in a real decision. The exception is the **cost per MW**, calibrated with an external reference: the *Data Centre Construction Cost Index 2025* by Turner & Townsend gives **US$10.0/W in Madrid**, about **€8.9 M/MW** at ~1.12 US$/€ (8.0 M€/MW was used before). It is a cited source, not a downloaded one ([link](https://reports.turnerandtownsend.com/data-centre-construction-cost-index-2025/data-centre-cost-trends)); it is checked in `data/FUENTES.md`.

### Data and formulas

Inputs: the indicators of `cpd.territorio` (cooling degree-days, slope, seismicity, distances to substations, land and water price, salary, % renewable) and **Mario's monthly price forecast** (`models/precio/prevision_mensual.csv`, with its central, lower and upper scenarios). Each year of operation is a block of 12 months and its price is the mean of them; if the useful life exceeds the forecast, the last annual level is kept. Arnau's price forecast was discarded (see section 9.7).

| CAPEX item | Formula |
|---|---|
| Building and facilities | `P · coste_mw_base · f_tier · f_pendiente · f_sísmico` |
| Electrical connection | Below 10 MW, fixed distribution cost. From 10 MW: bay + `distance to 220 kV · cost/km`; with P ≥ 100 MW and no 400 kV substation within 40 km, a transformer substation is added |
| Land (if bought) | `plot m² · urban land price · industrial factor` |
| IT equipment (optional) | Servers and racks |
| On-site photovoltaics (optional) | `MWp · cost/MWp` |

| Annual OPEX item | Formula |
|---|---|
| Energy | `P · uso · PUE · 8,760 · (price of the year + tolls) − photovoltaic energy · price` |
| Water | `P · uso · 8,760 · WUE · water price` |
| Staff | `headcount · average salary of the community · employer cost factor` |
| Maintenance and other | Percentages of the building CAPEX and total CAPEX |
| Rent (if rented) | `m² · land price · yield · (1 + CPI)^(t−1)` |

Adjustments by municipality: the real **PUE** and **WUE** depend on cooling degree-days (Mario's climate variable: the hotter, the higher the PUE), with the PUE bounded between 1.05 and 2.0; the slope factor ranges from 1.00 to 1.20 (bands of 0, 5, 10, 15 and 25%) and the seismic one from 1.00 to 1.08 (bands of 0, 0.04, 0.08, 0.12 and 0.16 g, those of the NCSR-02). The low-high **range** no longer combines all the extremes at once (before, ×0.85 and ×1.20 with the lower and upper price, a case that almost never happens): they are the **5th and 95th percentiles of 200 Monte Carlo simulations** (next section). CO₂ is also computed (national factor corrected by the community's renewable share), as well as the total cost over the useful life (with and without discounting) and, if an income per kW and month is given, the ROI and payback period.

**Crisis scenario**: replaces the first two years of the price series with 167.5 €/MWh (annual mean of the 2022 spot price) in the three scenarios. CAPEX does not change.

**Fit warnings** by municipality: costly electrical connection (P ≥ 50 MW and a 220 kV substation more than 30 km away), distant 400 kV substation (P ≥ 50 MW and more than 40 km away), water risk (evaporative or adiabatic cooling and stress ≥ 4) and seismic reinforcement (≥ 0.16 g).

### Uncertainty: Monte Carlo

`src/cpd/costes/incertidumbre.py` repeats the calculation 200 times (seed 42, reproducible). In each simulation:

- the **uncertain assumptions** are multiplied by a factor drawn from a **triangular** distribution between a low and a high value, with the central value as the mode (`INCERTIDUMBRES` table of the module);
- the **electricity price trajectory** is shifted, with a single random number per simulation, towards the 90% bands of Mario's forecast (which are its 5th and 95th percentiles). This way an expensive year tends to come with other expensive years.

| Assumption | Factor (low – high) | Reason |
|---|---|---|
| Cost per MW | ×0.80 – ×1.30 | Turner & Townsend: European markets range from about US$8 to 13/W |
| Bay, line, transformer substation and distribution connection | ×0.70 – ×1.50 | Unit grid costs: ±30-50% depending on the route |
| Industrial land factor | ×0.66 – ×1.20 | Between a third and a little over half of the urban one |
| Maintenance (% of CAPEX) | ×0.75 – ×2.00 | From 1.5% to 4% of the building CAPEX |
| Other: insurance, property tax (% of CAPEX) | ×0.50 – ×1.50 | From 0.5% to 1.5% |
| Tolls and charges | ×0.67 – ×1.40 | From 12 to 25 €/MWh depending on tariff and period |
| Staff (FTE per MW) | ×0.60 – ×1.50 | From 0.6 to 1.5 people per MW depending on automation and scale |

It is the same idea as Mario's error bands (empirical intervals from the backtesting), applied to a model without a historical series against which to measure the error.

### Example sizes

| Preset | IT power | Tier | Cooling | Utilisation |
|---|---|---|---|---|
| edge | 1 MW | II | air | 60% |
| enterprise | 10 MW | III | air | 70% |
| hyperscale | 100 MW | III | evaporative | 80% |

### Results

Medians of the 8,132 municipalities (all with complete data), with the price forecast by Mario (`models/costes/resumen.json`). The low-high range is the 5th and 95th percentiles of the simulation (`_bajo` and `_alto` in the JSON):

| Preset | CAPEX (P5 – P95) | Year 1 OPEX | Real PUE (median) | Most frequent warnings |
|---|---|---|---|---|
| edge (1 MW) | €9.0 M (8.1 – 10.7) | €1.2 M | 1.49 | Seismic reinforcement (131 municipalities) |
| enterprise (10 MW) | €108.6 M (97.8 – 129.1) | €13.6 M | 1.49 | Seismic reinforcement (131) |
| hyperscale (100 MW) | €963.0 M (850.6 – 1,148.5) | €131.4 M | 1.24 | Water risk (3,358), distant 400 kV substation (2,310), costly connection (1,621) |

- **Energy** is the dominant OPEX item (€97.2 M of the €131.4 M for the hyperscale) and the **building** the dominant CAPEX item (€916.7 M of €963.0 M).
- CAPEX varies by municipality mainly because of the **electrical connection** (enterprise: from €93 to €243 M, with the maximum in Haría, Lanzarote) and because of slope and seismicity.
- The **crisis scenario** (2022) raises year 1 OPEX by around 50% in all three sizes (48-50%).
- **Climate calibration**: the PUE is corrected with Mario's cooling degree-days. The equivalence was fitted with the 8,132 municipalities: 77 °C·day per °C of mean temperature (r = 0.88) and 334 °C·day at 15 °C, the reference temperature of the base PUE.

**Sensitivity analysis** (`sensibilidad_coste_vida_util` in `models/costes/resumen.json`): each assumption is taken to its low and high extreme, one at a time, and the swing in the total cost over the useful life is measured. Hyperscale (central: €2,516.9 M):

| Assumption | Swing in lifetime cost |
|---|---|
| **Electricity price** | **€1,756 M** |
| Cost per MW | €670 M |
| Maintenance (% of CAPEX) | €346 M |
| Tolls and charges | €174 M |
| Other (% of CAPEX) | €144 M |
| Staff (FTE per MW) | €49 M |

The order is the same for edge and enterprise. **The most influential input of M2 is Mario's price model**: more than the cost of building. This is why his forecast (and its bands) matters more than refining the cost assumptions.

Order-of-magnitude check: the central CAPEX of a 100 MW hyperscale must fall between €600 and 1,200 M, the range usually cited for announced projects in Spain. `python -m cpd costes` checks it and returns an error code if it is not met. With the current assumptions, the median (€963.0 M) and the minimum (€900 M) are within the range; the maximum (€1,242 M, municipality of Frigiliana) slightly exceeds it.

### Limitations

- Most assumptions are orders of magnitude; only the cost per MW has an external reference (Turner & Townsend, for Madrid). The factors in the uncertainty table are a reasoned judgement, not statistical estimates: the P5-P95 range is only as good as those factors.
- There is still no validation against real data centre costs: there is no public series with which to measure the model's error.
- No economies of scale: the cost per MW is the same for 1 MW as for 100 MW.
- The 10 MW jump in the connection is discontinuous: at 9.9 MW the distribution connection is paid and at 10 MW, the bay and the line.
- Salaries, water and tolls are kept constant (only rent rises with the CPI) and water has a single national price, so water stress is reflected in the warnings and in the score, not in OPEX.
- Photovoltaics uses a single set of equivalent hours for the whole of Spain and does not sell surplus.
- Industrial land has no open source: the urban land price is used with a factor of 0.5.
- **ROI** in the dashboard uses by default an all-inclusive income of €220/kW/month per kW of IT sold (wholesale colocation rent of about €130/kW/month plus the energy passed through, because the model's OPEX includes energy). It is an order of magnitude: with €140/kW/month, the rent without energy, the data centre would never pay back. The user changes it in the sidebar.

## 4.13 Validation with real data centres: classifier and SHAP (M4)

It complements the percentile validation of 4.9 with a machine learning model. Code: `src/cpd/validacion/`; metrics in `models/validacion/metricas.json` and figures `docs/figuras/13_validacion_*.png`; launched with `python -m cpd validar`.

**It is not the model that gives the score or the costs**: it is an external validation with two questions: (1) do the territorial indicators make it possible to tell apart the municipalities that already have a data centre from those that do not, even in a community the model has not seen?; (2) does the platform's 0-100 score rate municipalities where there are already data centres higher?

| Alternative | Chosen? | Reason |
|---|---|---|
| Logistic regression | Yes | Linear baseline model, interpretable and stable with few positives |
| Random Forest | Yes | Captures non-linearities without scaling; leaves of at least 5 samples |
| Gradient boosting (HGB) | Yes | Boosted-tree alternative |
| `DummyClassifier` (prevalence) | Yes, as a floor | Sets the level of "knowing nothing" |
| Neural networks | No | With so few positives they would overfit and be opaque |
| Hyperparameter search | No | With few positives, choosing them by cross-validation overfits; they are fixed in advance |

The reference model is chosen with a criterion fixed in advance: the **best pooled spatial PR-AUC** (with the extended label, the Random Forest). For SHAP the best **tree** model is used (it supports exact `TreeExplainer`).

**Label**: `hay_cpd`, whether the municipality contains at least one data centre. The list (`src/cpd/etl/centros_datos.py`) **merges PeeringDB (69) with OpenStreetMap**: the elements `telecom=data_center` and `building=data_center` (98 elements, Overpass query of 03-12-2026, ODbL licence), discarding those from OSM that are less than 500 m from a PeeringDB one (22). **145 centres** remain, of which 99 are assigned to Spanish municipalities (the other 46 are outside: Portugal, France, Andorra). It was extended because PeeringDB only covers colocation centres and with 34 positives the metrics had a lot of variance. Each facility is assigned to the municipality whose boundary contains it and, if it falls outside all of them (coast, simplified boundary), to the one with the nearest centroid within 10 km; otherwise it is left unassigned.

**Variables**: the numerical indicators of `cpd.territorio` (distances, coverages, climate, water stress, seismicity, terrain, population, renewables, education, salary and land price). Excluded, with their reason recorded in the JSON, are those that leak the label (`n_cpd_existentes`, `hay_cpd`, `dist_cpd_km`), the coordinates, the imputation flags, those that depend on the hypothetical data centre (`peso_cpd_red_ccaa_pct`) and the outputs of the score.

**Validation**: `GroupKFold` with 5 folds grouping by autonomous community, so that no community is in both training and test and neighbours do not leak. It is repeated 5 times with different seeds (42 plus the repetition) and compared with a stratified random split, which measures how much ignoring geography inflates the metrics. Everything goes inside a `Pipeline` (median imputation, scaling only in the logistic regression) that is refitted in each fold. Metrics: ROC-AUC, **PR-AUC** (the main one; its baseline is the prevalence and not 0.5) and recall among the 100 municipalities with the highest probability.

**Sensitivity**: the spatial validation is repeated without `poblacion_50km` or `dist_ixp_km` (variables that encode "being a big city") to see whether the model only learns that data centres are in cities.

**Explainability**: SHAP (`TreeExplainer`) on the best tree model refitted with all the municipalities, on the data centre probability, checking additivity.

**Contrast with the score**: the 0-100 score is used as if it were the probability of a classifier and measured with the same metrics. It is an **optimistic** contrast, because the default weights were fitted looking at these same data centres.

### Results

Run of 03-12-2026 (`models/validacion/metricas.json`): 145 centres (PeeringDB and OpenStreetMap), 99 assigned by boundary, in **51 positive municipalities out of 8,132** (prevalence of 0.63%), spread over 14 communities (before, 34 municipalities in 9). All 25 spatial folds have positives (before, 21 of 25). Means of 5 repetitions, pooled metrics over the out-of-sample predictions:

| Model | Spatial ROC-AUC | **Spatial PR-AUC** | Recall in the top 100 (spatial) | Random ROC-AUC | Random PR-AUC | Recall top 100 (random) |
|---|---|---|---|---|---|---|
| Baseline (prevalence) | 0.31 | 0.005 | 0.6% | 0.49 | 0.006 | 1.2% |
| Logistic regression | 0.90 | 0.256 | 37% | 0.96 | 0.352 | 52% |
| **Random Forest (chosen)** | 0.95 | **0.274** | 51% | 0.97 | 0.326 | 56% |
| Gradient boosting (HGB) | 0.93 | 0.260 | 49% | 0.97 | 0.301 | 53% |

![Spatial versus random cross-validation](../figuras/13_validacion_cv.png)

- **There is a signal well above chance** even when predicting communities the model has not seen: a PR-AUC of 0.274 is about 44 times the prevalence (0.0063). But the absolute precision is low: among the 100 most probable municipalities, the model gets right about 26 of the 51 with a data centre (recall of 51%); half are left out.
- **Ignoring geography inflates the metrics**: the random split gives a PR-AUC of 0.35 for the logistic regression against 0.26 for the spatial one.
- **Sensitivity without "big city"** (without population within 50 km or distance to the IXP): the spatial PR-AUC barely changes (Random Forest, 0.282; logistic, 0.262; HGB, 0.261). The model reconstructs the urban signal with other variables (density, airport, industrial land), so it mainly learns **where the market is today**.
- **SHAP** (Random Forest): the variables that weigh most are the population of 10 years ago (10.8% of importance), the population (10.5%), the % of industrial land (9.0%), density (8.8%), distance to the airport (8.5%) and to the motorway exit (8.0%; less distance, more data centres). The variables of urban size weigh most.

![SHAP of the best tree model](../figuras/13_validacion_shap.png)

**Contrast with the 0-100 score**:

| Measure | Value | Baseline |
|---|---|---|
| ROC-AUC of the score as a classifier | 0.87 | 0.5 |
| Recall in its top 100 municipalities | 17.6% | 1.2% by chance |
| Mean score of municipalities with / without a data centre | 63.5 / 46.9 | — |
| Spearman between score and model probability | 0.39 | — |
| Municipalities in common between both top 100s | 27 | — |
| ROC-AUC only among the 1,293 candidates | 0.70 | 0.5 |

By dimension (ROC-AUC), those that best separate municipalities with a data centre are transport (0.93), land (0.89), talent (0.84) and connectivity (0.80); energy hardly at all (0.65). **Climate (0.36) and water (0.45) go the wrong way or do not separate**: the real data centres are in Madrid and Barcelona, which are warmer and have more water stress than the north. This is not an error: the score values what suits a new data centre (cheaper cooling and water), whereas the current market has settled near the customers. It is the difference between **site suitability** and **market location**, and it is worth explaining in the defence.

**Honest reading.** With more and more varied data centres, the machine learning model **keeps the signal**, but the score fits **worse** than with the 69 from PeeringDB: ROC-AUC from 0.90 to 0.87 and recall of the top 100 from 27% to 18%. This was to be expected: the score's weights were revised with those 69 colocation centres, whereas the corporate and public data centres added by OpenStreetMap are distributed differently. This is why this is **the less circular of the two validations**: the label is no longer the same one with which the weights were chosen.

![Contrast with the score](../figuras/13_validacion_contraste.png)

**In the dashboard (decision I17).** The out-of-fold probability of the Random Forest with the spatial split (each municipality gets it from a model that has not seen its region) is saved in `models/validacion/probabilidad_municipios.csv` and shown as **similarity to the market**: its percentile among the 8,132 municipalities. 90 % of the municipalities with a data centre are above 90 (median 98.9) and the rest are around 50. The card combines it with the score: a score of 7 or more and a similarity of 90 or more means "established area"; a good score with a lower similarity means "possible opportunity". Among the 1,293 candidates there are 273 in the first group and 119 in the second (for example Guadarrama, score 8.0 and similarity 73). The score (1-10 grade) is not a feature of the classifier: it would be a leak and the contrast would no longer be independent.

### Limitations

- **Few positives** (51 municipalities): all the metrics have a lot of variance and a single municipality moves the recall by several points. There is no separate test set.
- **Incomplete and heterogeneous label**: PeeringDB is voluntary and OpenStreetMap is edited by contributors, so both under-represent real data centres (some of the "false positives" may be unregistered data centres) and the quality of coordinates varies. Neither distinguishes size: a cabinet and a campus count the same.
- **Urban bias**: the positives are concentrated in a few metropolitan areas; the model learns the geography of the current market, not site suitability.
- Variables by community do not vary within it and partly serve to identify it; with the split by community they cannot be memorised, but they do not provide municipal information either.
- **Correlation is not causation**: the model associating proximity to an airport with "there is a data centre" does not prove that the airport attracts data centres.

## 4.14 Comparison with the structure of Mario's models

Mario's forecasting models (consumption, peak and price) are the project's standard of rigour. This section compares them with Arnau's models (M2, M4 and the score) to decide what was worth imitating.

### Strengths and weaknesses of Mario's models

| Strengths | Weaknesses |
|---|---|
| Common framework (`ConfiguracionEntrenamiento` and `entrenar_y_guardar`), the same for consumption, peak and price | The 24-month price does not improve on the annual naive in MAE |
| Walk-forward backtesting and always against naive models (MASE) | Only 3 monthly cut-offs (72 points) for the long term |
| Empirical intervals from the backtesting errors (`bandas_de_error`) | 10-year bands extrapolated from 24-month errors |
| Comparison with an external reference (the REE forecast) | Score weights revised with the same 69 data centres that validate them |
| Versioned results (`metricas.json` and forecasts in CSV) | Relative normalisation (origin of the water failure) |
| A lot of data: 5,800 days of demand since 2011 and 113,000 hours of price | No exogenous gas or CO₂ variables |

### Arnau's models before the revision

- **M2**: no external validation and with a range that combined all the extremes at once.
- **M4**: only 34 positive municipalities.
- **Score**: the internal weights of the variables were chosen by judgement, without measuring their effect, and water saturated.

### What has been imitated and improved

| Mario's practice | Adaptation | Section |
|---|---|---|
| Error intervals (bands) | Probability intervals in M2 by Monte Carlo (P5-P95 of 200 simulations) | 4.12 |
| External reference (REE) | External reference for M2: Turner & Townsend, US$10.0/W in Madrid | 4.12 |
| A lot of data | More data in M4: OpenStreetMap, from 34 to 51 positives (+50%) | 4.13 |
| Measuring instead of assuming | Sensitivity analysis: tornado in M2 and stability of the ranking under the weights | 4.9 and 4.12 |
| Relative normalisation as a weakness | Optional absolute scale in the score for variables with physical meaning (water) | 4.11 |

### What has not been imitated and why

**Temporal backtesting** does not apply to M2, because there is no series of real data centre costs to compare with, nor to M4, which is a cross-section (one municipality, one label) and not a series. The equivalent in M4 is spatial cross-validation by autonomous community (section 4.13), which plays the same role: measuring the model with data it has not seen.

## 4.15 Reliability of the municipal score

Audit of 03-12-2026 of the 0-100 score of `cpd.viabilidad`. Validation code: `src/cpd/fiabilidad.py`; figures in `models/viabilidad/resumen.json` (`validacion_por_municipio`); launched with `python -m cpd puntuar`.

### Validation by municipality with a naive baseline

Among the 1,293 candidates and counting each municipality once, the **ROC-AUC** of the score is measured: the probability that a municipality with a data centre scores higher than one without (0.5 = chance). The 95% interval comes from 1,000 stratified bootstrap replicates (seed 42). It is compared with a **naive baseline**: ranking the municipalities by population alone.

| Data centre set | Municipalities with a data centre | AUC of the score | AUC with population alone |
|---|---|---|---|
| **Large operators** of colocation and hyperscale (main) | 15 | **0.90** [0.81-0.96] | 0.89 [0.81-0.96] |
| All (PeeringDB and OpenStreetMap) | 49 | 0.70 [0.63-0.78] | 0.88 [0.81-0.93] |
| OpenStreetMap only, **not used for fitting** | 16 | 0.60 [0.45-0.73] | 0.78 [0.63-0.89] |

- **Main set**: the large operators (Equinix, Digital Realty, Data4, NTT, Microsoft, Amazon…, list in `OPERADORES_GRANDES`) are the comparables to a large data centre like the one the platform evaluates. The score separates them very well, but **just as population does**.
- **Unseen sample**: the data centres that are only in OpenStreetMap were not used to revise the weights (PeeringDB municipalities are also removed from the negatives). There the score **is not distinguishable from chance** (the interval includes 0.5). Many are government and bank data centres, which are located where the organisation is and not for site suitability. **This sample must not be used to readjust the weights**: it is the only independent one.
- Comparing municipalities of similar size (population quartiles) the score still separates (AUC 0.65-0.69), and in a logistic regression it provides information beyond population (p = 0.007). The score is not just "big city", but it does not predict where the market is today any better than that.

### Internal robustness

| Test | Result |
|---|---|
| Min-max p2-p98 normalisation versus percentile ranges | Spearman 0.98; 41 of the top 50 coincide |
| Variables without data (neutral score 50) versus 0 or 100 | 55 candidates affected (almost all through `riesgo_sequia`), none in the top 50; maximum change 6.3 points |
| Drawn weights (Dirichlet) with concentration 40 / 10 / 3 | 8 / 7 / 1 of the top 10 stay on top; p05-p95 range of the rank in the top 50: 43 / 134 / 372 ranks |
| Compensation between dimensions | No municipality in the top 50 has a dimension below 25 |
| Data centre power (5, 50 and 300 MW) | Before, identical ranking; with the absolute scale for grid weight (decision I09), up to 2 points of change and the same top 10 |

### Limitations that remain open

- **Resolution**: between rank 10 and rank 50 there are only 3.8 points. This is why the dashboard shows the **score from 1 to 10 in half points** (`viabilidad.calificacion`: 1 + 9 · score / 100, rounded to 0.5) and, next to the rank, showed its **p05-p95 range** if the weights change (decision I11) until decision I22 fixed the weights. The 0-100 score is kept for the calculations and the validation.
- **Variables by community**: 23% of the weight is on variables that are almost constant within each community (distance to the IXP, renewables, higher education, weight on the grid). The community explains 61% of the variation of the score.
- **Relative scale**: the score compares candidates with each other, so it changes with the filters. Sevilla gets 51.6 by default and 41.7 if a million inhabitants within 50 km are required.
- **Missing variables**: the grid access capacity by node, the main real bottleneck, and the municipal land price.
- **Climate and water** are correlated (Spearman 0.63): in part they count the same thing twice.
