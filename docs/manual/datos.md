# 2 · Datos y modelos desde cero

Esta página reconstruye todo lo que el repositorio trae ya hecho: descarga los datos de las 16 fuentes, los limpia, construye el almacén, entrena los modelos y calcula la nota, los costes y la validación. **No es necesario para usar el dashboard**; sirve para actualizar los datos o comprobar que el proceso es reproducible.

<!-- diagrama: pipeline | Orden de las órdenes del pipeline completo -->
```mermaid
flowchart LR
    A[1 · descargar] --> B[2 · warehouse]
    B --> C[3 · entrenar consumo<br/>punta, precio]
    B --> D[4 · puntuar]
    C --> E[5 · costes]
    D --> F[6 · validar]
    E & F --> G[streamlit run app.py]
```

Las flechas son dependencias: `costes` necesita el precio previsto por `entrenar precio`, y `validar` usa la nota de `puntuar`. Los pasos sin flecha entre sí se pueden ejecutar en cualquier orden.

## Antes de empezar { #antes }

### Clave de AEMET (temperatura y clima) { #aemet }

La única fuente que necesita clave es AEMET, y es **gratuita**:

1. Entra en <https://opendata.aemet.es>, pulsa «Obtención de API Key», escribe tu correo y abre el enlace que te llega. La clave llega en otro correo.
2. Copia la plantilla de configuración:

    === "Windows (PowerShell)"

        ```powershell
        Copy-Item .env.example .env
        notepad .env
        ```

    === "Linux y macOS"

        ```bash
        cp .env.example .env
        nano .env
        ```

3. Pega la clave después del `=` en la línea `AEMET_API_KEY=`, **en una sola línea y sin comillas**, y guarda.

El fichero `.env` está en `.gitignore`: la clave **nunca** se sube al repositorio ni aparece en los registros. Sin clave, todo funciona salvo la temperatura: añade `--sin-temperatura` a la descarga y el modelo de consumo se entrena sin ella, con más error.

### Zonas inundables (descarga manual, opcional) { #inundacion }

El portal del MITECO pide resolver un CAPTCHA, así que estas dos capas **se descargan a mano**:

1. Abre la [página de láminas de inundación del MITECO](https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/zi-lamina.html).
2. Descarga `laminasPB-q100.zip` (península y Baleares) y `laminasCanarias-q100.zip`.
3. Déjalos, **sin descomprimir**, en la carpeta `data/raw/snczi/` del proyecto (créala si no existe).

La descarga del paso 1 los procesará y calculará el % de superficie inundable a 100 años de cada municipio. Sin ellos, la descarga avisa, el indicador queda pendiente y la ficha no lo muestra; el resto funciona igual.

## Paso 1 · Descargar y limpiar los datos { #descargar }

```bash
python -m cpd -v descargar
```

Descarga las 16 fuentes, guarda las respuestas originales en `data/raw/`, las limpia y valida, y escribe una tabla Parquet por conjunto de datos en `data/processed/`. La opción `-v` muestra el progreso.

- **Tiempo**: de 10 a 20 minutos la primera vez (la API de REE tarda unos 15 s por año de demanda diaria, y el terreno descarga 408 teselas). Las siguientes veces solo baja lo nuevo.
- **Espacio**: unos 2 GB en `data/raw/` (modelo del terreno ~950 MB, Aqueduct ~250 MB, OpenStreetMap ~40 MB…).

Al terminar, cada tabla muestra una línea de resultado:

```text
[OK] demanda_diaria: 5802 filas (2011-01-01 → 2026-11-19), huecos=0
[OK] precio_horario: 113016 filas (2013-12-31 23:00 → 2026-11-22 22:00), huecos=0
[OK] temperatura_diaria: 5803 días (2011-01-01 → 2026-11-20), sin dato=0
```

`[OK]` indica que la tabla ha pasado la validación. `[REVISAR]` indica que hay algo que mirar en `data/processed/validacion_electricidad.json`. `[AVISO]` indica que una fuente opcional no está (por ejemplo, las zonas inundables).

Opciones para descargas parciales o más rápidas:

| Opción | Omite |
|---|---|
| `--sin-ccaa` | La demanda mensual por comunidad |
| `--sin-horaria` | La demanda cada 5 minutos (la más lenta la primera vez) |
| `--sin-temperatura` | AEMET (si no tienes clave) |
| `--sin-municipios` | Los municipios y su clima |
| `--sin-transporte` | Las distancias a la autovía y al aeropuerto |
| `--sin-territorio` | Conectividad, red eléctrica, relieve, sismicidad, agua, renovables y socioeconomía |

## Paso 2 · Construir el Data Warehouse { #warehouse }

```bash
python -m cpd warehouse
```

Carga las tablas limpias en `data/warehouse/cpd.duckdb` con el modelo en estrella. Tarda unos segundos y es **idempotente**: se puede repetir sin duplicar datos. De aquí leen la nota, los costes, la validación y el dashboard.

## Paso 3 · Entrenar los modelos de previsión { #entrenar }

```bash
python -m cpd entrenar consumo
python -m cpd entrenar punta
python -m cpd entrenar precio
```

Cada orden valida el modelo con backtesting frente a los modelos ingenuos, lo entrena con todo el histórico y guarda en `models/<objetivo>/` el modelo, las métricas (`metricas.json`) y las previsiones a 90 días y a 10 años. Tardan de 2 a 6 minutos cada una. La tabla de resultados se lee así: el modelo bueno es el que tiene **menor MAE y un MASE por debajo de 1** (mejora al ingenuo semanal).

```text
Corto plazo (backtesting diario)
  modelo                 MAE       MAPE %   MASE
  gradient_boosting      21,395.1  2.94     0.71
  ingenuo_semanal        41,251.5  5.69     1.37
```

## Paso 4 · Calcular la nota de viabilidad { #puntuar }

```bash
python -m cpd puntuar
```

Calcula la nota de los 8.132 municipios para un CPD de 50 MW (por defecto) y guarda `models/viabilidad/puntuacion_municipios.csv` y `resumen.json`, con la validación frente a los CPD reales y el análisis de estabilidad. Las opciones (`--potencia-mw`, `--comunidad`, `--top`…) están en la [línea de comandos](linea-comandos.md#puntuar).

## Paso 5 · Calcular los costes { #costes }

```bash
python -m cpd costes
```

Calcula el CAPEX y el OPEX de los tres CPD de ejemplo (1, 10 y 100 MW) en todos los municipios, con 200 simulaciones de Monte Carlo, y escribe `models/costes/costes_<tamaño>.csv` y `resumen.json`. **Necesita la previsión de precio del paso 3.** Comprueba además que el CAPEX de un hyperscale cae entre 600 y 1.200 M€ y termina con error si no es así.

## Paso 6 · Validar con los CPD reales { #validar }

```bash
python -m cpd validar
```

Entrena los clasificadores con validación cruzada espacial, calcula SHAP y contrasta la nota. Escribe `models/validacion/metricas.json`, `probabilidad_municipios.csv` (el parecido al mercado que muestra la ficha) y las figuras `docs/figuras/13_validacion_*.png`. Tarda varios minutos. Conviene ejecutarlo **después de `puntuar`** para que el contraste use la nota actual.

## Paso 7 · Abrir el dashboard { #dashboard }

```bash
streamlit run app.py
```

Ya con todo regenerado. Continúa en [Usar el dashboard](dashboard.md).

## Qué queda generado { #resultado }

```text
data/raw/                         respuestas originales de cada fuente (no se sube a git)
data/processed/*.parquet          tablas limpias y validadas
data/processed/mapa_municipios.geojson
data/processed/validacion_electricidad.json
data/warehouse/cpd.duckdb         Data Warehouse (no se sube a git)
models/consumo|punta|precio/      métricas y previsiones
models/viabilidad/                nota de cada municipio y validación
models/costes/                    CAPEX y OPEX por municipio y tamaño
models/validacion/                clasificador, SHAP y parecido al mercado
```

| Variable de entorno | Por defecto | Uso |
|---|---|---|
| `CPD_DATA_DIR` | `./data` | Guardar los datos en otro disco o carpeta |
| `CPD_MODELS_DIR` | `./models` | Guardar los modelos en otra carpeta |
| `AEMET_API_KEY` | en `.env` | Clave de AEMET OpenData |
