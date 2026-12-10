> 🌐 [Castellano](../07_manual_instalacion.md) · [English](../en/07_manual_instalacion.md) · **Català**

# 7. Manual d'instal·lació i desplegament

## 7.1 Requisits

| Component | Versió | Notes |
|---|---|---|
| Sistema operatiu | Windows 10/11, Linux o macOS | |
| Python | 3.11, 3.12 o 3.13 | https://www.python.org/downloads/ (a Windows, marcar "Add python.exe to PATH") |
| Git | 2.40 o superior | https://git-scm.com/ |
| Connexió a internet | Només per a la descàrrega de dades | L'API de REE és pública i no necessita clau |
| Disc | ~2 GB | Entorn virtual (~400 MB), dades d'electricitat (~60 MB) i, per al territori, les tessel·les del terreny (~950 MB), el ZIP de WRI Aqueduct (~250 MB), OpenStreetMap (~40 MB) i el pendent calculat (~230 MB) |

## 7.2 Instal·lació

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

Si `pytest` acaba amb tots els tests en verd (`passed`), la instal·lació és correcta.

> A PowerShell, si en activar l'entorn apareix un error d'"execució de scripts deshabilitada", executa una vegada `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Veure el dashboard sense claus ni descàrregues

El repositori ja inclou les taules processades que llegeix el dashboard (`data/processed/`, uns 14 MB de dades públiques) i els resultats dels models (`models/`). Després d'instal·lar, n'hi ha prou amb:

```bash
streamlit run app.py
```

S'obre a http://localhost:8501. **No cal cap clau ni executar el pipeline**: la clau d'AEMET (apartat 7.3) només la fa servir la descàrrega de dades (`python -m cpd descargar`), i es pot ometre amb `--sin-temperatura`. Sense el magatzem DuckDB (`data/warehouse/`, que no es puja), el dashboard llegeix les mateixes dades dels Parquet. El JSON original de PeeringDB tampoc es puja perquè porta correus i telèfons de contacte: el dashboard pren els mateixos 69 CPD de `data/processed/cpd_existentes.parquet`.

## 7.3 Clau d'AEMET (temperatura)

El model de consum usa la temperatura d'AEMET, que necessita una **clau gratuïta**:

1. Entra a https://opendata.aemet.es → "Obtención de API Key", posa el teu correu i obre l'enllaç que et arriba.
2. Copia la plantilla de configuració i edita-la:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
3. Enganxa la clau després del `=` a la línia `AEMET_API_KEY=` i desa.

El fitxer `.env` és a `.gitignore`: la clau **mai** es puja al repositori. Sense clau, la plataforma funciona igual, però el model de consum s'entrena sense temperatura (amb més error, vegeu l'informe d'anàlisi).

## 7.4 Primera posada en marxa (pipeline complet)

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

Els passos 6 i 7 usen els resultats dels anteriors: executa `entrenar precio` abans de `costes` i `puntuar` abans de `validar` si vols que el contrast usi la puntuació actual.

La primera descàrrega és la més lenta: l'API de REE triga uns 15 s a servir cada any de demanda diària. Les execucions següents només descarreguen els períodes nous.

En acabar, s'hauran creat:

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

## 7.5 Variables d'entorn

| Variable | Per defecte | Ús |
|---|---|---|
| `CPD_DATA_DIR` | `./data` | Moure les dades a un altre disc o carpeta compartida |
| `CPD_MODELS_DIR` | `./models` | Moure els models entrenats |
| `AEMET_API_KEY` | — (a `.env`) | Clau d'AEMET OpenData per a la temperatura |

## 7.6 Actualització periòdica

Per mantenir les dades i les previsions al dia, es programa la seqüència de l'apartat 7.4 (sense l'opció `-v`):

- **Windows**: Programador de tasques → Crear tasca bàsica → setmanal → acció `.venv\Scripts\python.exe` amb arguments `-m cpd descargar` (i una tasca per pas, o un `.bat` amb les quatre ordres).
- **Linux**: `crontab -e` → `0 6 * * 1 cd /ruta/proyecto && .venv/bin/python -m cpd descargar && .venv/bin/python -m cpd warehouse && .venv/bin/python -m cpd entrenar consumo && .venv/bin/python -m cpd entrenar precio`

## 7.7 Integració contínua

Cada Pull Request i cada push a `main` o `desarrollo` executa a GitHub Actions (`.github/workflows/ci.yml`):

1. `ruff check` i `ruff format --check`: estil i errors estàtics.
2. `pytest` en Python 3.11, 3.12 i 3.13, amb informe de cobertura.

Els tests no necessiten connexió: usen un client de REE simulat i sèries sintètiques.

## 7.8 Resolució de problemes

| Símptoma | Causa probable | Solució |
|---|---|---|
| `REEError: No se pudo descargar ...` | L'API de REE no respon o està saturada | Tornar a executar més tard; allò ja descarregat queda a la memòria cau |
| `[REVISAR] transporte: OpenStreetMap no responde` | Els servidors públics d'Overpass estan saturats | Tornar a executar més tard; mentrestant, si mai no s'ha descarregat, el transport queda com a dimensió pendent |
| `FileNotFoundError: ... demanda_diaria.parquet` en entrenar | No s'ha executat la descàrrega | Executar `python -m cpd descargar` |
| `[AVISO] Sin AEMET_API_KEY en .env` | No hi ha clau d'AEMET | Seguir l'apartat 7.3 |
| `AEMETError: ... 401 ... API key invalido` | Clau mal copiada (espais, cometes o incompleta) | Tornar-la a enganxar a `.env`, en una sola línia |
| `AEMET intento ... HTTP 429` | Límit de peticions per minut d'AEMET | No fer res: el client espera i reintenta tot sol |
| `ModuleNotFoundError: No module named 'cpd'` | Entorn virtual no activat o paquet no instal·lat | Activar `.venv` i executar `pip install -e .` |
| `duckdb.IOException: Could not set lock` | El dashboard o un altre procés té obert el warehouse | Tancar l'altre procés i repetir |
| `[REVISAR] infraestructura: ...` o `[REVISAR] agua: ...` | Overpass saturat o el servidor de WRI no respon | Tornar a executar `python -m cpd descargar`; allò ja descarregat queda a la memòria cau |
| `[AVISO] Sin municipios.parquet: se omiten los indicadores territoriales` | Es va executar la descàrrega sense els municipis (`--sin-municipios`) | Executar `python -m cpd descargar` complet |
| `Sin clima_municipios.parquet: sus indicadores quedan pendientes` | No s'ha descarregat AEMET (sense clau) | Seguir l'apartat 7.3; mentrestant el clima queda com a dimensió pendent i el PUE i el WUE dels costos (que depenen dels graus-dia de refrigeració) no són definitius |
| `FileNotFoundError: ... prevision_mensual.csv` en executar `costes` | Falta la previsió de preu | Executar `python -m cpd entrenar precio` |
