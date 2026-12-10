> 🌐 [Castellano](../07_manual_instalacion.md) · **English** · [Català](../ca/07_manual_instalacion.md)

# 7. Installation and deployment manual

## 7.1 Requirements

| Component | Version | Notes |
|---|---|---|
| Operating system | Windows 10/11, Linux or macOS | |
| Python | 3.11, 3.12 or 3.13 | https://www.python.org/downloads/ (on Windows, tick "Add python.exe to PATH") |
| Git | 2.40 or later | https://git-scm.com/ |
| Internet connection | Only for downloading data | The REE API is public and needs no key |
| Disk | ~2 GB | Virtual environment (~400 MB), electricity data (~60 MB) and, for the territory, the terrain tiles (~950 MB), the WRI Aqueduct ZIP (~250 MB), OpenStreetMap (~40 MB) and the calculated slope (~230 MB) |

## 7.2 Installation

```bash
# 1. Clonar el repositorio
git clone https://github.com/mario-perez30/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos.git
cd Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos

# 2. Crear y activar un entorno virtual
python -m venv .venv
.venv\Scripts\activate             # Windows (PowerShell o CMD)
source .venv/bin/activate          # Linux / macOS

# 3. Instalar el paquete y sus dependencias
pip install -e ".[dev]"            # con herramientas de desarrollo (tests, ruff)
# o bien: pip install -e .         # solo ejecución

# 4. Comprobar la instalación
pytest
```

If `pytest` finishes with all tests green (`passed`), the installation is correct.

> In PowerShell, if an error saying "script execution is disabled" appears when activating the environment, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

### Viewing the dashboard without keys or downloads

The repository already includes the processed tables the dashboard reads (`data/processed/`, about 14 MB of public data) and the model results (`models/`). After installing, just run:

```bash
streamlit run app.py
```

It opens at http://localhost:8501. **No key is needed and the pipeline does not have to be run**: the AEMET key (section 7.3) is only used by the data download (`python -m cpd descargar`), and it can be skipped with `--sin-temperatura`. Without the DuckDB warehouse (`data/warehouse/`, which is not uploaded), the dashboard reads the same data from the Parquet files. PeeringDB's original JSON is not uploaded either because it contains contact emails and phone numbers: the dashboard takes the same 69 data centres from `data/processed/cpd_existentes.parquet`.

## 7.3 AEMET key (temperature)

The consumption model uses temperature from AEMET, which requires a **free key**:

1. Go to https://opendata.aemet.es → "Obtención de API Key", enter your email and open the link you receive.
2. Copy the configuration template and edit it:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
3. Paste the key after the `=` on the `AEMET_API_KEY=` line and save.

The `.env` file is in `.gitignore`: the key is **never** uploaded to the repository. Without a key, the platform works the same, but the consumption model is trained without temperature (with a larger error, see the analysis report).

## 7.4 First start-up (full pipeline)

```bash
python -m cpd -v descargar         # 1. ETL: REE, municipios, transporte, AEMET y territorio → data/raw → data/processed (10-20 min la primera vez; el territorio añade OpenStreetMap, el relieve y el agua)
python -m cpd warehouse            # 2. Carga del Data Warehouse DuckDB (segundos); de él leen la puntuación, los costes y el dashboard
python -m cpd entrenar consumo     # 3. Validación y entrenamiento de los modelos de demanda (~2-5 min)
python -m cpd entrenar punta       #    Modelo de potencia punta y comparación con REE (~3-6 min)
python -m cpd puntuar              # 5. Puntuación de viabilidad de cada municipio (segundos)
python -m cpd entrenar precio      # 4. Validación y entrenamiento de los modelos de precio (~2-5 min)
python -m cpd costes               # 6. CAPEX y OPEX de los tres CPD de ejemplo en cada municipio (segundos; necesita la previsión de precio del paso 4)
python -m cpd validar              # 7. Validación con CPD reales: clasificador y SHAP (varios minutos)
```

Steps 6 and 7 use the results of the previous ones: run `entrenar precio` before `costes` and `puntuar` before `validar` if you want the comparison to use the current score.

The first download is the slowest: the REE API takes about 15 s to serve each year of daily demand. Subsequent runs only download the new periods.

When it finishes, the following will have been created:

```
data/raw/ree/...                         respuestas originales de la API
data/processed/*.parquet                 tablas limpias
data/processed/validacion_electricidad.json
data/warehouse/cpd.duckdb                Data Warehouse
models/consumo/  y  models/precio/       modelos, métricas y previsiones
models/costes/                           CAPEX y OPEX por municipio y preset
models/validacion/metricas.json          validación con CPD reales
docs/figuras/13_validacion_*.png         figuras de la validación
```

## 7.5 Environment variables

| Variable | Default | Use |
|---|---|---|
| `CPD_DATA_DIR` | `./data` | Move the data to another disk or shared folder |
| `CPD_MODELS_DIR` | `./models` | Move the trained models |
| `AEMET_API_KEY` | — (in `.env`) | AEMET OpenData key for temperature |

## 7.6 Periodic update

To keep the data and forecasts up to date, schedule the sequence in section 7.4 (without the `-v` option):

- **Windows**: Task Scheduler → Create Basic Task → weekly → action `.venv\Scripts\python.exe` with arguments `-m cpd descargar` (and one task per step, or a `.bat` with the four commands).
- **Linux**: `crontab -e` → `0 6 * * 1 cd /ruta/proyecto && .venv/bin/python -m cpd descargar && .venv/bin/python -m cpd warehouse && .venv/bin/python -m cpd entrenar consumo && .venv/bin/python -m cpd entrenar precio`

## 7.7 Continuous integration

Every Pull Request and every push to `main` or `desarrollo` runs in GitHub Actions (`.github/workflows/ci.yml`):

1. `ruff check` and `ruff format --check`: style and static errors.
2. `pytest` on Python 3.11, 3.12 and 3.13, with a coverage report.

The tests need no connection: they use a simulated REE client and synthetic series.

## 7.8 Troubleshooting

| Symptom | Probable cause | Solution |
|---|---|---|
| `REEError: No se pudo descargar ...` | The REE API is not responding or is overloaded | Run again later; what has already been downloaded stays in the cache |
| `[REVISAR] transporte: OpenStreetMap no responde` | The public Overpass servers are overloaded | Run again later; in the meantime, if it has never been downloaded, transport remains a pending dimension |
| `FileNotFoundError: ... demanda_diaria.parquet` when training | The download has not been run | Run `python -m cpd descargar` |
| `[AVISO] Sin AEMET_API_KEY en .env` | There is no AEMET key | Follow section 7.3 |
| `AEMETError: ... 401 ... API key invalido` | Key copied incorrectly (spaces, quotes or incomplete) | Paste it again in `.env`, on a single line |
| `AEMET intento ... HTTP 429` | AEMET's per-minute request limit | Do nothing: the client waits and retries on its own |
| `ModuleNotFoundError: No module named 'cpd'` | Virtual environment not activated or package not installed | Activate `.venv` and run `pip install -e .` |
| `duckdb.IOException: Could not set lock` | The dashboard or another process has the warehouse open | Close the other process and repeat |
| `[REVISAR] infraestructura: ...` or `[REVISAR] agua: ...` | Overpass overloaded or the WRI server is not responding | Run `python -m cpd descargar` again; what has already been downloaded stays in the cache |
| `[AVISO] Sin municipios.parquet: se omiten los indicadores territoriales` | The download was run without the municipalities (`--sin-municipios`) | Run the full `python -m cpd descargar` |
| `Sin clima_municipios.parquet: sus indicadores quedan pendientes` | AEMET has not been downloaded (no key) | Follow section 7.3; in the meantime climate remains a pending dimension and the PUE and WUE of the costs (which depend on cooling degree days) are not final |
| `FileNotFoundError: ... prevision_mensual.csv` when running `costes` | The price forecast is missing | Run `python -m cpd entrenar precio` |
