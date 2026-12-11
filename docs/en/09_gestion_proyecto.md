> 🌐 [Castellano](../09_gestion_proyecto.md) · **English** · [Català](../ca/09_gestion_proyecto.md)

# 9. Project management and version control

## 9.1 Team

| Member | GitHub user | Responsibility |
|---|---|---|
| Mario Pérez | `mario-perez30` | Prediction of electricity consumption and price; repository infrastructure |
| Arnau Higueras | — | Territorial data (connectivity, electricity grid, relief, seismicity, water), CAPEX/OPEX cost model, validation with real data centres and dashboard map |

## 9.2 Repository

https://github.com/mario-perez30/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos

```
├── .github/              CI (GitHub Actions) y plantillas de PR e issues
├── data/                 Data Lake y Data Warehouse (datos generados fuera de git)
│   └── FUENTES.md        Catálogo de fuentes
├── docs/                 Esta documentación
├── models/               Modelos, métricas y previsiones
├── scripts/              Utilidades (generación del documento Word)
├── src/cpd/              Código fuente
│   ├── etl/              Extracción, transformación y validación
│   ├── features/         Ingeniería de variables
│   ├── models/           Modelos predictivos (consumo, punta, precio)
│   ├── costes/           Modelo de costes CAPEX y OPEX
│   ├── validacion/       Validación con CPD reales (clasificador y SHAP)
│   ├── territorio.py     Une las tablas por municipio
│   ├── warehouse.py      Data Warehouse
│   └── cli.py            Línea de comandos
└── tests/                Tests automáticos
```

## 9.3 Branching workflow

Until 30-11-2026 a simplified *Git Flow* workflow was followed (`feature/* → desarrollo → main`). The final integration (PR #21, 10-12-2026) went straight into `main` and, since 11-12-2026, **`main` is the default branch and the only integration branch**; `desarrollo` is kept unused as a historical record:

```
main ──●────●────●────●────●────●─────────── deliverable version (everything enters by Pull Request)
        ╲  ╱ ╲  ╱ ╲  ╱ ╲  ╱ ╲  ╱
ramas    ●    ●    ●    ●    ●               one branch per implementation
```

| Branch | Use |
|---|---|
| `main` | Default, integration and deliverable branch. Every PR targets it, it must always pass CI and deliveries are tagged (`v1.0.0`). |
| `desarrollo` | Integration branch until 30-11-2026 (PRs #1 to #19). Kept unused. |
| `feature/<tema>` | New functionality (`feature/etl-electricidad`, `feature/prediccion-consumo`) |
| `fix/<tema>` | Bug fixes |
| `docs/<tema>` | Documentation |
| `chore/<tema>` | Configuration, CI, maintenance |

Rules:

1. Nobody pushes directly to `main`.
2. Every change enters through a **Pull Request** with the template filled in (what changes, how it was tested, checklist).
3. **CI must be green** and another member must approve the PR.
4. It is integrated with *squash and merge* to keep a clean history and the branch is deleted.

### Recommended branch protection on GitHub

*Settings → Branches → Add branch ruleset* for `main`:

- Require a pull request before merging (1 approval).
- Require status checks to pass: `Estilo (ruff)` and `Tests (Python 3.11/3.12/3.13)`.
- Block force pushes.

## 9.4 Commit messages

*Conventional Commits* format in Spanish: `tipo(ámbito): resumen en imperativo`.

| Type | Use |
|---|---|
| `feat` | New functionality |
| `fix` | Fix |
| `docs` | Documentation |
| `test` | Tests |
| `refactor` | Internal change without changing behaviour |
| `chore` / `ci` | Configuration, dependencies, CI |

## 9.5 Automatic checks

| Check | Tool | When |
|---|---|---|
| Style and static errors | `ruff check`, `ruff format --check` | Every PR and push |
| Unit and integration tests | `pytest` (Python 3.11, 3.12, 3.13) | Every PR and push |
| Coverage | `pytest-cov` (downloadable report in CI) | Every PR and push |
| Data quality | ETL validation report | Every download |
| Model quality | Backtesting against baseline models | Every training run |

## 9.6 Integration history

| PR | Branch | Content |
|---|---|---|
| 1 | `chore/estructura-repo` | Package, configuration, CI, templates, contribution rules |
| 2 | `feature/etl-electricidad` | REE client, demand and price ETL, validation, Data Warehouse |
| 3 | `feature/prediccion-consumo` | Time variables, backtesting, consumption models |
| 4 | `feature/prediccion-precio` | Price models, hourly profile, data centre cost |
| 5 | `docs/documentacion-entrega` | Delivery documentation and Word document generator |
| 6 | `ci/acciones-node24` | CI actions upgraded to Node 24 versions |
| 7 | `feature/temperatura-aemet` | AEMET temperature (ETL, 7-day forecast and consumption model) |
| 8 | `feature/etl-demanda-horaria` | Peninsular hourly demand and peak power since 2019 |
| 9 | `feature/modelo-punta` | Peak power model and comparison with REE |
| 10 | `docs/demanda-horaria` | Documentation of hourly demand and peak |
| 11 | `feature/etl-municipios` | INE municipalities with population, area and coordinates |
| 12 | `feature/etl-clima-municipal` | Recent climate of each municipality with all AEMET stations |
| 13 | `feature/puntuacion` | Multi-criteria viability score and validation with real data centres |
| 14 | `docs/puntuacion` | Documentation of the score |
| 15 | `feature/dashboard` | Streamlit dashboard and simulator |
| 16 | `docs/dashboard` | Dashboard documentation (placeholders for connectivity) |
| 17 | `feature/integracion-arnau` | Integration of Arnau Higueras's work: territorial ETLs, costs, validation, map and documentation |

From PR 7 onwards the rule of **one branch and one PR per implementation** is followed (data, model and documentation separately). If a branch depends on another, the base is merged first and the next one is created from the updated `desarrollo`; this avoids stacked branches.

## 9.7 Integration of Arnau Higueras's work

Arnau developed, in his own repository (`p3-planificacion-cpd`, package `p3_planificacion_cpd`, bronze/silver/gold layers, YAML in `config/`, MkDocs website and `uv`), a territorial data module, a cost model and a validation. The integration, on the `feature/integracion-arnau` branch created from `desarrollo`, **adapts that work to Mario's architecture** (package `cpd`, `raw` and `processed` zones, DuckDB, constants in the code) and discards what was already solved or clashed with it.

```mermaid
flowchart LR
    subgraph Arnau[Repositorio de Arnau]
        A1[ingesta y geo] --> A2[silver: indicadores]
        A2 --> A3[M1 nota 1-10]
        A2 --> A4[M2 costes]
        A2 --> A5[M4 validación]
        A6[M3 precio]
    end
    subgraph Mario[Plataforma cpd]
        B1[cpd.etl nuevos] --> B2[territorio.py]
        B2 --> B3[viabilidad 0-100]
        B2 --> B4[costes]
        B2 --> B5[validacion]
        B6[modelo de precio de Mario] --> B4
        B3 --> B7[dashboard: pestaña Mapa]
        B4 --> B7
    end
    A1 -. adaptado .-> B1
    A4 -. adaptado .-> B4
    A5 -. adaptado .-> B5
    A3 -. descartado .-> B3
    A6 -. descartado .-> B6
```

### What was adapted

| Arnau's component | Where it ends up | Changes |
|---|---|---|
| Ingestion and cleaning of connectivity, substations, ports, industrial land, relief, seismicity, water, renewables, salary, education and land price | `src/cpd/etl/` (`conectividad`, `infraestructura`, `relieve`, `sismicidad`, `agua`, `renovables`, `socioeconomia`) | One module per source with `descargar` and `ejecutar()`; they write `data/processed/*.parquet` with Mario's `codigo_ine` key and the 8,132 rows. Caching and retries use `cpd.etl.descargas` |
| Simplified map | `etl/geometrias.py` | Same method (300 m topological simplification), starting from the GISCO GeoJSON that Mario was already downloading |
| Indicator join (`silver/indicadores`) | `cpd/territorio.py` | One table per municipality read by the score, the costs, the validation and the dashboard |
| Variables of the score dimensions | `CRITERIOS` in `cpd/viabilidad.py` | They enter as criteria within Mario's dimensions; the weights between dimensions do not change |
| M2 CAPEX and OPEX | `src/cpd/costes/` | The assumptions in `config/costes.yaml` become named constants; the electricity price is Mario's; the PUE and WUE use Mario's cooling degree days |
| M4 validation with real data centres | `src/cpd/validacion/` | Parameters in a `dataclass`; the comparison uses Mario's 0-100 score |
| Clickable map and cost card | `dashboard_mapa.py`, `mapa.py`, `ficha_costes.py` | New "Map" tab, with the cost panel in the sidebar |
| Arnau's DuckDB warehouse | `cpd/warehouse.py` | Six new fact tables within Mario's star schema |

### What was discarded and why

| Discarded | Reason |
|---|---|
| 1-10 viability score (M1) and its "large data centre" weights | Mario's 0-100 score already exists and was approved by the teaching staff; having two scores would confuse the user. M1's variables are reused as criteria in Mario's score |
| Electricity price forecast (M3) | Mario already has a price model validated with backtesting; M2 uses its monthly forecast |
| Municipalities, population, climate (AEMET), REE demand and prices, motorway exit and airport, population within 50 km | Already downloaded and processed by Mario; they are not duplicated |
| MkDocs, `uv`, `mkdocs.yml` | The official documentation is the Markdown in `docs/` with the Word generator; the environment is `pip` + `pyproject.toml` |
| `config/` YAML files | Mario does not use YAML: the assumptions become named constants in the modules |
| Bronze/silver/gold layers and `data/almacen.duckdb` | `raw`, `processed` and `data/warehouse/cpd.duckdb` are kept |
| CNMC, Ookla and TeleGeography downloads | They do not give a figure for the 8,132 municipalities or have a restrictive licence (see `data/FUENTES.md`) |
| Arnau's EDA (correlations, comparison with data centres) | Its figures were from his version of the data; they must be recalculated with the current tables (pending) |

### Integration decisions

| Id | Decision | Reason |
|---|---|---|
| I01 | Mario's architecture and conventions prevail | It is the version approved by the teaching staff and the one that already has CI and delivery documentation |
| I02 | Arnau's variables enter as criteria within Mario's dimensions, without touching `PESOS_DIMENSION` | The validation already done is preserved; connectivity and water go from pending to calculated |
| I03 | In energy and land, Mario's variables keep their proportion and come to weigh 40 % of the dimension | Prevents the new variables from entirely displacing the existing ones |
| I04 | If a territorial table is missing, its criteria are ignored instead of failing | Allows running the platform in parts and downloading only what is needed |
| I05 | `cpd.territorio.cargar_indicadores()` is the only input of score, costs, validation and dashboard | Everything sees the same data and mismatches are avoided |
| I06 | Melilla has no row in `fact_renovables_ccaa` | Mario's `dim_territorio` does not include it; left as an improvement |
| I07 | The score, cost and validation figures are not final until the climate (AEMET) is downloaded | The PUE in the costs and an entire dimension of the score depend on it |
| I08 | Arnau's decision log is kept in full in `docs/10_bitacora_arnau.md` | Traceability of decisions; it is not rewritten so as not to lose the original reason |
| I09 | The data centre's consumption relative to its community's demand is scored on an absolute scale: 100 at 0 % and 0 at 25 % or more (`PESO_RED_MAXIMO_PCT`) | With min-max, multiplying consumption by a constant changed no score: the power in the panel did not influence the score (identical ranking with 5, 50 and 300 MW). Now it does, though little because the variable weighs 2.4 % of the total (50 → 300 MW: −1.0 points on average, −2 at most; the top 10 does not change). The 25 % is a reasoned threshold, not a measured one. Discarded: a logarithmic scale or raising the variable's weight without validating it |
| I10 | The validation of the score counts each municipality once and is measured with ROC-AUC, bootstrap interval and a population baseline in three sets: large operators (main), all, and only unseen OpenStreetMap (`cpd.fiabilidad`) | Counting data centres, Madrid weighed as many times as it has data centres (median percentile 91.0 per data centre versus 88.7 per municipality) and without a baseline it was not visible that population alone separates equally well or better (AUC 0.89 versus 0.90 for large operators; 0.78 versus 0.60 for unseen). The OSM data centres are not used to readjust weights. Discarded: removing the percentile validation (the dashboard and the CLI use it) |
| I11 | The score the user sees is from 1 to 10 in half points (`viabilidad.calificacion`, linear from the 0-100 score) and the rank comes with its p05-p95 range if the weights change (`estabilidad.anadir_a_tabla`) in the ranking and on the card | The brief asks for a score from 1 to 10 and between rank 10 and rank 50 there are only 3.8 points: a decimal out of 100 gave the appearance of a precision that does not exist. The 0-100 score remains in the table, the CSV and the validation. Discarded: rescaling by percentiles (the score would depend even more on the candidates) and rounding to integers (the top ten would almost all tie at 8) |
| I12 | Dashboard redesign: "Aurora" style (dark background with violet and cyan gradients, glass cards), a single page with a cover and five numbered sections, traffic-light map with colour-blind mode, a single map with real data centres as an option, and CSS-only animations (`cpd.estilo`) | The user wanted it to look like a current, modern and dynamic website; Streamlit is kept because of the defence deadline (12/12). Design and plan in `docs/superpowers/`. Discarded: a separate website with an API (5-7 days and it replaced the dashboard), keeping the tabs, the "Aurora" and "Atardecer" colour scales for the map, and JavaScript that touches Streamlit's DOM (fragile). The automatic centring on the chosen zone is lost with the ranking map |
| I13 | Sidebar with the essentials in view (reference size, IT power and zone) and the rest in four collapsed blocks (technical details, costs, filters and weights, with a button to reset them); the tolls move to section 03 and the colour-blind mode next to the map | It had 23 controls open at once and you had to scroll a long way to reach the weights; the tolls only affect the simulator. User's decision after assessing the controls. No option is removed and no calculation changes. The warning "Pendientes de datos: ." that appeared empty is fixed along the way. It remains pending that the PUE is not adjusted when the cooling is chosen |
| I14 | Dashboard for the end user: without the energy and model-quality sections; language selector (Castellano, English and Català) with the `cpd.traducciones` catalogue and numbers in each language's format; the PUE jumps to the typical one for the chosen cooling (`ficha_costes.pue_de_refrigeracion`), and the initial PUE goes from 1.3 to 1.50 (air); real data centres in Aurora pink (#f472b6) with a white border | User's request: the dashboard is for the end user, and the PUE and the cooling could contradict each other (immersion with PUE 1.3). Pink is not in the traffic-light scale or in viridis and shows up on the dark background, where black got lost. A test requires English and Catalan translation of all text in the code. The translated drop-downs carry a key per language so as not to show the old label. With the initial PUE of 1.50 the default score changes slightly (data centre weight on the grid). Discarded: translating municipality and province names |
| I15 | Documentation translated into English (`docs/en/`) and Catalan (`docs/ca/`): the 11 documents with the same file names, language links on the first line of each and in the README; the Word deliverable is still generated from the Spanish version only (`generar_docx.py` skips the language line) | User request, matching the dashboard's language selector (I14). Same file names so that links between documents do not change. Interface texts use those in the `cpd.traducciones` catalogue. Rejected: translating the names of municipalities, communities, sources and the code. Spanish is the reference version: every change to a document must be carried over to its two translations |
| I16 | Dashboard that answers more of the brief's questions: the map card shows the **return on investment** (ROI and payback years, with an all-inclusive income of €220/kW/month editable in "Costs"), the **energy and water per year** and the **sizing** (plot, racks, servers and staff); the simulator again shows the **national electricity demand over 10 years**, with and without the data centre, and its energy cost and footprint become those of the cost model (M2) | The assessment against the brief on 08-12-2026 found two questions with no answer in the dashboard (10-year demand and return on investment, although the models calculated them) and two different energy costs for the same municipality: the card added €18/MWh of tolls and corrected the PUE for climate, and the simulator used €0 and the nominal PUE. The tolls field is removed from the simulator: a single source of truth. The income includes energy because the OPEX includes it (with €140/kW/month, the rent without energy, it would never pay back) |
| I17 | The dashboard shows the **similarity to the market** from the machine learning model (M4) in the card and in the ranking: the percentile of the out-of-fold probability of the Random Forest with a spatial split, saved by `python -m cpd validar` in `models/validacion/probabilidad_municipios.csv` (`cpd.mercado`). The card combines it with the score (score ≥ 7 and similarity ≥ 90: established area; high score and lower similarity: possible opportunity). The 1-10 grade and the ranking stability are excluded as classifier features | The brief asks to predict viability with machine learning and M4 only validated from outside. It is shown next to the score and not blended into it because they measure different things (site suitability versus market location, section 4.13) and because the score does not beat population against the data centres not used to tune the weights (section 4.15). The out-of-fold probability is used so that the model does not "remember" the municipalities it was trained on. When regenerating it, the 1-10 grade turned out to be a feature: it was a leak and was excluded. The threshold of 90 is the one exceeded by 90 % of the municipalities with a data centre |
| I18 | The score, the costs, the validation and the dashboard read the indicators from the **Data Warehouse** (`vw_indicadores_municipio` view) and the demand by community from `fact_demanda_mensual`. The warehouse also loads the socio-economic data, the land and water prices and the existing data centres, and `dim_territorio` includes the provinces and Melilla. If the warehouse is missing or older than any Parquet file, a warning is logged and the Parquet files are read | The assessment against the brief pointed out that nobody read the star-schema warehouse and that it lacked tables. The view reproduces the join that `cpd.territorio` did in pandas, and a test checks that both give the same table (identical in the real data, types included). The date check avoids serving stale data if a Parquet file is regenerated without reloading the warehouse. Loading everything revealed a bug: Melilla was not in `dim_territorio` because the communities came only from the REE demand, so it lost its renewable share |
| I19 | New variables by municipality: **average humidity, mean wind and maximum gust** (AEMET, from the nearest station that measures each one), **mean age, % under 18 and aged 65 or over and net income per person** (INE, Household Income Distribution Atlas), **registered unemployment** and its % over the population aged 18 to 64 (SEPE) and **% of area in the 100-year flood zone** (SNCZI, ready pending the manual download). They are in the warehouse, in the indicators table and in a "Municipality context" block of the card; **they are not part of the score or of M4** | They were gaps in the brief pointed out in the assessment (ageing, unemployment, humidity, wind, flooding). They are not added to the score because the weights were approved at Gate 2 and changing them days before the defence would move the whole ranking without a validation to back it. They were tried in M4: the spatial PR-AUC of the Random Forest dropped from 0.274 to 0.255 and the best model became the logistic regression (absolute unemployment repeats urban size), so they are excluded for that reason. The SNCZI download asks for a CAPTCHA and is not automated: the ETL logs a warning and the indicator stays pending until the ZIP files are placed in `data/raw/snczi` |
| I20 | Three **data centre requirements** in the sidebar, which exclude municipalities: **minimum renewables** in the region (%), **maximum round-trip latency** to the nearest internet exchange (ms; straight-line distance × 1.5 for the cable route, at 200 km/ms) and **maximum WUE** (L/kWh, estimated with the chosen cooling and the municipality's heat, the same calculation as the cost model). Empty, they exclude nothing, and neither does a municipality without the data. If no candidate is left, the dashboard warns and says how many municipalities each filter removes on its own | The brief asks to configure the data centre with its requirements and before only size, PUE and cooling could be chosen. They are treated as **filters** and not as weights because they are the client's yes-or-no conditions, so the score of those that pass does not change. With 0 candidates the page failed with an error; now it explains which filter to relax. Latency is a physical estimate (the real cable route is unknown), which is why the help explains it |
| I21 | Cover with only the title and subtitle: the three figures (candidates, best score and municipalities with a data centre) and the fixed navigation bar are removed. The number of **candidates** moves to **just above the map**, and the population filters (of the municipality and within 50 km) start at **0** | Requested by the user: the cover was cluttered and the sections are reached by scrolling. The number of candidates matters mostly when looking at the map, which is where the effect of the filters is seen. With the filters at 0 all municipalities are shown at first and each user raises the minimum they need. The M4 validation and the command line keep their own minimums (5,000 and 100,000) |
| I22 | The card is compacted: score and rank in one row, the similarity to the market in one line with its reading, without the rank range if the weights change, and the radar with margins so that all seven axes are visible ("Land" used to be cut off) and without the radial axis figures. The **weights are removed from the sidebar**: the score always uses those of Gate 2. The ranking table **always shows the top 150**, without "Positions if the weights change", "Top-10 prob." or "Similarity to the market", and the table of the 150 or of all municipalities can be downloaded as CSV | Requested by the user: you had to scroll a lot to see the whole card and the radar was not fully visible. With fixed weights the score is the same for every user and matches the one validated in M4; since they no longer change, the stability analysis against the weights stays in the report (section 4.9) but is no longer computed in the dashboard, which is faster. The similarity to the market remains in each municipality's card |
| I23 | The costs of the chosen municipality (CAPEX, OPEX, lifetime cost, CO₂, items, OPEX year by year, return and resources) move from the card column to **below the map, full width**: four figures in one row, the three charts in another and the return next to the resources. The candidates box above the map (I21) is also removed: the number remains in the ranking indicators | Requested by the user. In the narrow card column the costs required a lot of scrolling and the charts were small; at full width they can be read at a glance and the card on the right keeps only the score and its explanation |
| I24 | Map with a single view: the **Canary Islands** are drawn shifted into a **box at the bottom left** (as in INE maps; the box covers the coast of Morocco, which is not analysed), and the "View" selector (Peninsula and Balearic Islands, Canary Islands or the whole of Spain) is removed. The map has a **minimum zoom** and **bounds**: you cannot zoom out beyond Spain or drag around the rest of the world. Real data centres in the Canary Islands are also drawn in the box | Requested by the user: you could zoom out to the whole world and you had to change view to see the Canary Islands. The geometries are shifted instead of using a second deck.gl view because Streamlit controls the view state and only supports one. The bounds use deck.gl's `maxBounds`, available in the version bundled with Streamlit 1.68; with a low initial zoom, deck.gl fits Spain to the width of each screen. The real coordinates do not change in the data: they are only moved when drawing |
| I25 | The **best municipalities table fits the width** without scrolling right: the province goes in brackets next to the municipality, the columns have a fixed, narrow width, and the 0-100 score and the strong and weak points are removed from the screen (both CSV downloads still have all the columns). The comparison table of the **cost simulator** shows readable, translated names (Climate, Energy, Days ≥ 35 °C, Inhabitants within 50 km…) instead of the internal names (`nota_clima`, `dias_calor_35`…) | Requested by the user. The 0-100 score repeats the 1-10 score, and the strong and weak points are the highest and lowest of the scores already visible in the row; removing them was what it took to fit a 1400 px screen with the sidebar open. Both tables share a single column configuration function, so the names match |
| I26 | The project is called **Emplaza** (from the Spanish *emplazar*: to choose where to put something), with the slogan "Let data decide where your data will live". Logo: a violet location pin with a server rack inside and pink lights (the dashboard's Aurora colours). It appears on the dashboard cover (above the slogan, which replaces "Where to build a data centre?"), as the browser tab icon and title, and in the README and the documentation index (light or dark version depending on the GitHub theme). The files are in `src/cpd/recursos/` and `docs/figuras/` | Requested by the user. Emplaza was chosen over Atalaya, Solar (confused with photovoltaics) and Nodo Ibérico (long) because it says what the platform does and works in Spanish, Catalan (*emplaçar*) and English (*emplacement*). The tab icon is a PNG because Streamlit does not accept SVG as `page_icon`; the cover logo is embedded as `data:` so it does not depend on serving static files |
| I27 | Visual review of the whole page (at 1280, 1400 and 1600 px and in the three languages, with automatic checks for clipped, overlapping or overflowing text): slogan without the clipped "g"; map tooltip visible even when it goes past the map; map bounds with a margin so the Canary Islands box is never cut whatever the map's shape; colour legend below the map (above it, the fullscreen button covered it); metric texts that wrap or shrink instead of being cut with "…"; area selectors with their own text ("All of Spain", "All provinces") instead of Streamlit's "Choose options"; translucent header so text does not pass under the menu, and no "Deploy" button; narrower side margins; ranking that fits the width at 1280 px too (score columns as wide as their title, full municipality name and score with the language's decimal separator); simulator comparison transposed (municipalities as columns) and tall enough for every row | Requested by the user with screenshots of the clipped tooltip and the slogan's "g". One thing does not depend on the code: when you click a municipality, Streamlit draws the rest at 40 % opacity to highlight the chosen one; it is a fixed value of the component and cannot be changed from Python |
| I28 | **Ranks without ties**: each candidate municipality has a different rank. They are sorted by the 0-100 score and, if two municipalities have the same one, alphabetically by name ignoring accents and capital letters (`viabilidad.ordenar_y_numerar`). Before, ties shared a rank (for example, six municipalities at 52 and the next one at 59) | Requested by the user: the table showed many municipalities with the same rank. Ties are broken within the same 0-100 score and not within the same 1-10 score so as not to lose the order given by the score: otherwise, the first of those with an 8.5 would be the first in the alphabet |
| I29 | The repository includes the **processed tables the dashboard reads** (`data/processed/*.parquet`, the map GeoJSON and a validation JSON: about 14 MB of public data), so the teacher can open it after cloning without keys or downloads. The `pendiente/` folder (230 MB of intermediate DTM tiles), the DuckDB warehouse (the dashboard works without it by reading the Parquet files) and PeeringDB's raw JSON are left out: it contains 47 contact emails and 34 phone numbers, so the dashboard takes the same 69 data centres from `cpd_existentes.parquet` when the JSON is missing. Checked by cloning the repository into an empty folder: the dashboard opens without errors and the tests pass. The cost model speed test moves to a 2 s limit with the best of three measurements: with 1 s and a single measurement it failed on the clean clone (1.5 s) without the code being any slower | The teacher has to be able to review the web app without the team's keys. The only key (`AEMET_API_KEY`) is used only by the download, not by the dashboard; what was missing after cloning was the data, which was outside git. Uploading the 2.2 GB of raw data and the warehouse (not needed for the dashboard) and uploading PeeringDB's JSON as is (third-party contact data) were rejected |
| I30 | To merge the PR into `main`, commit `db30a51` from `main`, which updated the **initial prototype**, is dropped: `main` is merged with the `ours` strategy, so it stays in the history but its files (prototype data and models, `integrate_real_data.py`, `src/etl/municipal_dataset.py`) do not come back | That prototype is replaced by the current architecture (`src/cpd`), which already integrates the real data; keeping it alongside would duplicate code and data. Its `.gitignore` change is already covered by the current one. Keeping its files next to the new ones was rejected |
| I31 | The documentation delivered is a **MkDocs Material website** (`mkdocs.yml`, `docs/` folder), which `.github/workflows/documentacion.yml` checks with `mkdocs build --strict` on every PR and publishes to GitHub Pages (`gh-pages` branch) on every change to `main`; not the Word document. Main section with the structure **Approach** (objective and hypotheses H1-H6), **Objectives and technologies** (how each objective is met, with what and why), **Experiments** (what was tried, results and what stays or goes) and **Conclusions**, plus **User manual**, **Video** (with the test cases and the script, pending the video) and **Reports**. Reports 01-06, 09 and 10 remain the detailed version and are linked from the new sections; their outdated statuses are fixed. The `en/` and `ca/` translations, the Word document and manuals 07 and 08 are left out of the website | Requested by the user: the website is the deliverable. Partly reverses the discarding of MkDocs in this section (back then the Word document was the deliverable). The reports are reused rather than rewritten to avoid two versions of the same figures. *Settings → Pages* must be enabled once on GitHub. Rejected: updating the Word document (`generar_docx.py` is untouched) and translating the website for now |
| I32 | **Wikipedia-style links**: the terms in `scripts/web/terminos.yml` (about 60: CPD, PUE, DuckDB, Holt-Winters, PR-AUC, REE…) are highlighted and linked, the first time they appear on each page, to the page that explains them, with their definition on hover. A MkDocs *hook* (`scripts/web/enlaces_wiki.py`) does it at build time and also generates the glossary from the same file. It does not link inside headings, code, existing links or on the target page itself | Requested by the user. Doing it at build time avoids writing hundreds of links by hand that would go stale, and `mkdocs build --strict` checks that every target and anchor exists. Rejected: Markdown abbreviations (they give the definition but do not lead to the page) and linking every occurrence (it clutters the text) |
| I33 | New **user manual** on the website (`docs/manual/`): installation, data and models from scratch (AEMET key, manual SNCZI download and the pipeline in order), using the dashboard with 10 screenshots, command line and Python, maintenance and deployment, and common problems. It replaces manuals 07 and 08 on the website. The screenshots come from a clean clone of `main` with `scripts/web/capturas_dashboard.py` (Playwright with the system's Edge or Chrome, no browser downloads) | Requested by the user: a manual that explains everything, from downloading the data to using the page. Manuals 07 and 08 had the pipeline in another order and outdated text. With a script, the screenshots can be repeated when the dashboard changes. Rejected: manual screenshots |
| I34 | **Numbered diagrams and charts**: 19 diagrams (Mermaid and one schematic) and 57 figures with a "Figure N · title" caption, their own anchor and a paragraph explaining how to read them, gathered in a **list of figures** (`informes/figuras.md`). A second *hook* (`scripts/web/figuras.py`) numbers them from a `<!-- figura: id \| title -->` comment above each one, in menu order. Ten new charts are computed from the real results in `models/` (`scripts/web/graficos_web.py`) | Requested by the user: graphical elements with their explanation and properly indexed. The comments are invisible on GitHub, so the reports read the same there. The charts use the colour-blind-safe categorical palette. Rejected: the Mermaid entity-relationship diagram (too wide to read; replaced by two stars) and the Mermaid Gantt for the validation (illegible text; replaced by a chart) |

### Arnau's decision-log decisions that remain in force

They are identified by the `D..` number in [the decision log](10_bitacora_arnau.md).

| Group | Decisions | Summary |
|---|---|---|
| Connectivity | D26, D27, D46-D49, D104, D107, D108, D109 | PeeringDB for the IXPs, placed at the mean of their data centres; correct the ESpanix coordinates and not those of IXPlay; SETID coverage per municipality with FTTH, 100 Mbps and 1 Gbps for the latest year |
| Electricity grid, ports and land | D78-D85, D90 | OpenStreetMap via Overpass; substations by maximum voltage (220 and 400 kV); ports without marinas; industrial land as % of the municipality with overlaps merged |
| Relief and seismicity | D58-D60, D91, D92, D95-D97, D125, D130 | Copernicus DEM GLO-90 with Horn slope at ~180 m; NCSR-02 Annex 1 matched by province and normalised name, with manual aliases; seismic bands of the standard |
| Water | D35, D36, D93, D94 | WRI Aqueduct 4.0 instead of the EEA's WEI+; value of the centroid's sub-basin or the nearest one; current and 2050 stress |
| Data by community and province | D30-D32, D50-D52, D65-D69, D101-D103 | INE (salary, education, water cost), REE (renewables by community) and MIVAU (urban land price); imputation of Ceuta and Melilla |
| Costs (M2) | D06, D07, D155, D157-D163, D164, D174, D175, D177, D181 | Parametric *bottom-up* model without ML; purchase or rental; connection according to power; 2022-type crisis scenario; low-high bands with the lower and upper price |
| Validation (M4) | D137, D144-D151 | `hay_cpd` label; spatial validation by community with repetitions, grouped PR-AUC, sensitivity without the large city, and SHAP; result not touched up |
| Dashboard | D25, D178 | Map simplified to 300 m; pydeck with click selection |

### Arnau's decision-log decisions that no longer apply

| Group | Decisions | Why they no longer apply |
|---|---|---|
| Redoing the project, 1-10 score, weights and M1 | D01-D03, D126-D134, D152-D154 | Replaced by Mario's 0-100 score |
| Configuration and tools | D10, D12-D14, D16, D20, D34, D61, D127, D180 | They depend on the `config/` YAML files, MkDocs and `uv` |
| Own layers and warehouse | D21-D24, D98, D100, D110-D119, D156 | Mario already has municipalities and a warehouse; only tables are added |
| AEMET climate | D39-D45, D71-D75, D105, D106, D118, D120-D122 | The climate is Mario's (`etl/aemet.py` and `clima_municipal.py`) |
| REE demand and prices, municipalities and population | D29, D53-D57, D63, D64 | Mario downloads them; Arnau only contributed the renewable share |
| Electricity price forecast (M3) | D166-D173 | Mario's model is used |
| Arnau's EDA | D135, D136, D138-D143 | It must be recalculated on the current tables |
| Arnau's dashboard | D179 | The score is recalculated with Mario's score and the costs with `cpd.costes` |
