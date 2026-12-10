> 🌐 [Castellano](../05_visualizacion.md) · **English** · [Català](../ca/05_visualizacion.md)

# 5. Data visualisation report

## 5.1 Design criteria

The project's visualisations follow these criteria, which apply both to the figures in the reports and to the dashboard:

| Criterion | Application |
|---|---|
| One message per chart | The title says what is shown ("Average demand by day of the week"), not just the variable. |
| Chart chosen by the question | Evolution → lines; comparison between categories → sorted horizontal bars; relationship between variables → scatter plot; uncertainty → shaded band. |
| Context | Events that explain anomalies (lockdown, gas crisis) are marked with shaded bands. |
| Visible uncertainty | Every forecast is drawn with its 90 % interval. Never just the central line. |
| Noise versus trend | Daily series in thin grey and a moving average in colour on top. |
| Restrained, consistent colour | Blue for the main data or the model, orange for events or comparison, grey for references and naive models. |
| Clear units | GWh/day for daily demand, TWh for annual demand, €/MWh for price and M€ for costs. |

## 5.2 Catalogue of visualisations

| Figure | Type | Question it answers | Report |
|---|---|---|---|
| Daily demand with moving average | Line + event band | Is demand growing? What happened in 2020? | 4.2 |
| Monthly and weekly seasonality | Bars | When is the most electricity consumed? | 4.2 |
| Daily price with moving average | Line + event band | How has the price evolved? | 4.3 |
| Hourly price profile by year | Lines | At what hours is energy cheapest? | 4.3 |
| Demand versus price | Scatter plot by period | Are they related? | 4.4 |
| Demand by autonomous community | Sorted horizontal bars | Where is consumption concentrated? | 4.5 |
| Backtesting | Lines: actual / model / naive | Is the model reliable? | 4.7 |
| 10-year forecast | Line + interval | How will it evolve? | 4.7 |
| Daily curve and peak by season | Lines + grouped bars | At what time and in what season is the peak? | 4.6 |
| Temperature and demand | Scatter plot + mean per degree; bars by horizon | How much does temperature influence it? | 4.7 |
| Annual cost of the data centre | Bars with range | How much will the energy cost? | 4.8 |

## 5.3 Tools

- **matplotlib**: static figures for the reports (`scripts/informe_analisis.py`), exported to PNG for the delivery document.
- **Plotly + Streamlit**: interactive charts for the dashboard (zoom, hover information, filters).

## 5.4 Dashboard visualisations

The dashboard (`streamlit run app.py`) uses **Plotly**, which is interactive: zoom, panning and hover information.

| Visualisation | Type | Question it answers | Design decision |
|---|---|---|---|
| Viability map (section 01 · Explore the map) | Choropleth map of the 8,132 municipalities (pydeck) | Where are the best municipalities? | Each municipality is painted with the colour scale from section 5.5 (red → green, or *viridis* in colour-blind mode) with its boundary; with the "Show real data centres" switch, existing data centres appear as pink dots (#f472b6) with a white border to contrast with the real market; excluded ones are in grey |
| Ranking table | Table with the score of each dimension | Why does a municipality score high or low? | The top 150 with the 1-10 grade and the seven 0-100 scores in narrow columns, to compare dimensions at a glance and fit the width (decision I25); the rank range if the weights change was removed in decision I22 |
| Simulator indicators | Cards (KPIs) | How much will the data centre consume and cost? How much does it weigh on the grid? | The central value in large type and the range with the low and high price in the label, so uncertainty is always in view |
| National demand over 10 years (simulator) | Line with a 90 % band and a dotted pink line with the data centre added | How will demand evolve and how much does the data centre weigh on it? | The band is always drawn; the weight of the data centre is also given in text because, for a 50 MW data centre (0.2 % of demand), the two lines almost touch (decision I16) |
| Score by dimension | Horizontal bars 0-100 | Where does the chosen municipality fall short? | Fixed scale from 0 to 100 so that two municipalities are comparable |
| Energy forecasts | Line with shaded band | How will demand, peak and price evolve? | The 90 % band is always drawn: a forecast without an interval conveys false certainty. Since decision I14 they are not in the dashboard (it is for the end user) except the 10-year demand, which returns inside the simulator with decision I16; the figures remain in this report |
| Model quality | Metrics tables | Is each model reliable? | Each model next to its naive baseline models and, for the peak, next to the REE forecast. Since decision I14 it is not in the dashboard (it is for the end user); the figures remain in this report |
| Connectivity | Scores per dimension in the radar and in the map card | Are there fibre and an internet exchange point nearby? | Connectivity is one more dimension of the score (20 %); it is seen in the map coloured by that score and in the radar of the card (section 5.5) |

## 5.5 Municipality map and cost card

The section "01 · Explore the map" incorporates three visualisations from Arnau Higueras's module. The map uses **pydeck** (`GeoJsonLayer`) and not Plotly or Folium because it draws the 8,132 polygons with WebGL and allows a municipality to be selected with a click.

| Visualisation | Type | Question it answers | Design decision |
|---|---|---|---|
| Municipality map | Choropleth map (polygons with boundary) | Where is each municipality and what score does it have? | Colour scale from least to most viable with a legend; those excluded by the filters in grey. It is coloured by the overall grade or by the score of one dimension. A single view of Spain with the Canary Islands in an inset at the bottom left, minimum zoom and bounds (decision I24). The GeoJSON is simplified (300 m) so that it loads in a few seconds |
| Dimension radar | Radar chart | What is the chosen municipality good or bad at? | Seven axes with a fixed 0-100 scale to compare municipalities; a single shape per municipality |
| CAPEX and OPEX breakdown | Bars per item | Where does the money go? | Items are sorted by size and the amount is in M€ |
| OPEX year by year | Line with band | How does the cost of operating evolve and with what uncertainty? | The band is the range between the lower and upper electricity price of Mario's forecast: price uncertainty is what dominates OPEX |

**Map colour scale**:

- By default, **red → yellow → green** (ColorBrewer's RdYlGn palette), because it reads without a legend as "less viable → more viable".
- The scale is **stretched between the least viable and the most viable candidate** (currently, from 22.8 to 80.4), and the legend shows those two values: with a fixed scale from 0 to 100, no candidate would reach the colours at the extremes.
- **Colour-blind mode** (switch next to the map controls): changes to *viridis* (purple → yellow), perceptually uniform and legible with protanopia, deuteranopia and tritanopia and in greyscale. The default red-green is not, which is why the switch exists.
- **Boundaries**: each municipality is outlined with its own darkened colour; the width grows with zoom (maximum 1.5 px) so that, at the scale of Spain, the 8,132 boundaries do not cover the scale.
- Grey for what is excluded, as in 5.1.

The map is not the only way to reach a municipality: the search by name gives the same result for anyone who cannot use a mouse.
