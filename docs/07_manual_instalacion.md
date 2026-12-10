> 🌐 **Castellano** · [English](en/07_manual_instalacion.md) · [Català](ca/07_manual_instalacion.md)

# 7. Manual de instalación y despliegue

## 7.1 Requisitos

| Componente | Versión | Notas |
|---|---|---|
| Sistema operativo | Windows 10/11, Linux o macOS | |
| Python | 3.11, 3.12 o 3.13 | https://www.python.org/downloads/ (en Windows, marcar "Add python.exe to PATH") |
| Git | 2.40 o superior | https://git-scm.com/ |
| Conexión a internet | Solo para la descarga de datos | La API de REE es pública y no necesita clave |
| Disco | ~2 GB | Entorno virtual (~400 MB), datos de electricidad (~60 MB) y, para el territorio, las teselas del terreno (~950 MB), el ZIP de WRI Aqueduct (~250 MB), OpenStreetMap (~40 MB) y la pendiente calculada (~230 MB) |

## 7.2 Instalación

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

Si `pytest` termina con todos los tests en verde (`passed`), la instalación es correcta.

> En PowerShell, si al activar el entorno aparece un error de "ejecución de scripts deshabilitada", ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Ver el dashboard sin claves ni descargas

El repositorio ya incluye las tablas procesadas que lee el dashboard (`data/processed/`, unos 14 MB de datos públicos) y los resultados de los modelos (`models/`). Tras instalar, basta con:

```bash
streamlit run app.py
```

Se abre en http://localhost:8501. **No hace falta ninguna clave ni ejecutar el pipeline**: la clave de AEMET (apartado 7.3) solo la usa la descarga de datos (`python -m cpd descargar`), y se puede omitir con `--sin-temperatura`. Sin el almacén DuckDB (`data/warehouse/`, que no se sube), el dashboard lee los mismos datos de los Parquet. El JSON original de PeeringDB tampoco se sube porque lleva correos y teléfonos de contacto: el dashboard toma los mismos 69 CPD de `data/processed/cpd_existentes.parquet`.

## 7.3 Clave de AEMET (temperatura)

El modelo de consumo usa la temperatura de AEMET, que necesita una **clave gratuita**:

1. Entra en https://opendata.aemet.es → "Obtención de API Key", pon tu correo y abre el enlace que te llega.
2. Copia la plantilla de configuración y edítala:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
3. Pega la clave después del `=` en la línea `AEMET_API_KEY=` y guarda.

El fichero `.env` está en `.gitignore`: la clave **nunca** se sube al repositorio. Sin clave, la plataforma funciona igual, pero el modelo de consumo se entrena sin temperatura (con más error, ver el informe de análisis).

## 7.4 Primera puesta en marcha (pipeline completo)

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

Los pasos 6 y 7 usan los resultados de los anteriores: ejecuta `entrenar precio` antes de `costes` y `puntuar` antes de `validar` si quieres que el contraste use la puntuación actual.

La primera descarga es la más lenta: la API de REE tarda unos 15 s en servir cada año de demanda diaria. Las siguientes ejecuciones solo descargan los periodos nuevos.

Al terminar, se habrán creado:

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

## 7.5 Variables de entorno

| Variable | Por defecto | Uso |
|---|---|---|
| `CPD_DATA_DIR` | `./data` | Mover los datos a otro disco o carpeta compartida |
| `CPD_MODELS_DIR` | `./models` | Mover los modelos entrenados |
| `AEMET_API_KEY` | — (en `.env`) | Clave de AEMET OpenData para la temperatura |

## 7.6 Actualización periódica

Para mantener los datos y las previsiones al día, se programa la secuencia del apartado 7.4 (sin la opción `-v`):

- **Windows**: Programador de tareas → Crear tarea básica → semanal → acción `.venv\Scripts\python.exe` con argumentos `-m cpd descargar` (y una tarea por paso, o un `.bat` con los cuatro comandos).
- **Linux**: `crontab -e` → `0 6 * * 1 cd /ruta/proyecto && .venv/bin/python -m cpd descargar && .venv/bin/python -m cpd warehouse && .venv/bin/python -m cpd entrenar consumo && .venv/bin/python -m cpd entrenar precio`

## 7.7 Integración continua

Cada Pull Request y cada push a `main` o `desarrollo` ejecuta en GitHub Actions (`.github/workflows/ci.yml`):

1. `ruff check` y `ruff format --check`: estilo y errores estáticos.
2. `pytest` en Python 3.11, 3.12 y 3.13, con informe de cobertura.

Los tests no necesitan conexión: usan un cliente de REE simulado y series sintéticas.

## 7.8 Resolución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `REEError: No se pudo descargar ...` | La API de REE no responde o está saturada | Volver a ejecutar más tarde; lo ya descargado queda en caché |
| `[REVISAR] transporte: OpenStreetMap no responde` | Los servidores públicos de Overpass están saturados | Volver a ejecutar más tarde; mientras tanto, si nunca se ha descargado, el transporte queda como dimensión pendiente |
| `FileNotFoundError: ... demanda_diaria.parquet` al entrenar | No se ha ejecutado la descarga | Ejecutar `python -m cpd descargar` |
| `[AVISO] Sin AEMET_API_KEY en .env` | No hay clave de AEMET | Seguir el apartado 7.3 |
| `AEMETError: ... 401 ... API key invalido` | Clave mal copiada (espacios, comillas o incompleta) | Volver a pegarla en `.env`, en una sola línea |
| `AEMET intento ... HTTP 429` | Límite de peticiones por minuto de AEMET | No hacer nada: el cliente espera y reintenta solo |
| `ModuleNotFoundError: No module named 'cpd'` | Entorno virtual no activado o paquete no instalado | Activar `.venv` y ejecutar `pip install -e .` |
| `duckdb.IOException: Could not set lock` | El dashboard u otro proceso tiene abierto el warehouse | Cerrar el otro proceso y repetir |
| `[REVISAR] infraestructura: ...` o `[REVISAR] agua: ...` | Overpass saturado o el servidor de WRI no responde | Volver a ejecutar `python -m cpd descargar`; lo ya descargado queda en caché |
| `[AVISO] Sin municipios.parquet: se omiten los indicadores territoriales` | Se ejecutó la descarga sin los municipios (`--sin-municipios`) | Ejecutar `python -m cpd descargar` completo |
| `Sin clima_municipios.parquet: sus indicadores quedan pendientes` | No se ha descargado AEMET (sin clave) | Seguir el apartado 7.3; mientras tanto el clima queda como dimensión pendiente y el PUE y el WUE de los costes (que dependen de los grados-día de refrigeración) no son definitivos |
| `FileNotFoundError: ... prevision_mensual.csv` al ejecutar `costes` | Falta la previsión de precio | Ejecutar `python -m cpd entrenar precio` |
