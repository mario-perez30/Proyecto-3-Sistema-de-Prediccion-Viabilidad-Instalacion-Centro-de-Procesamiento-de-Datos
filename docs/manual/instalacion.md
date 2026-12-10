# 1 · Instalación

## Requisitos { #requisitos }

| Componente | Versión | Notas |
|---|---|---|
| Sistema operativo | Windows 10/11, Linux o macOS | |
| Python | 3.11, 3.12 o 3.13 | <https://www.python.org/downloads/>. En Windows, marca «Add python.exe to PATH» al instalar |
| Git | 2.40 o superior | <https://git-scm.com/> |
| Navegador | Chrome, Edge o Firefox recientes | El mapa usa WebGL |
| Disco | 1 GB para ver el dashboard; unos 3 GB para el pipeline completo | Entorno virtual (~400 MB), datos procesados (~14 MB) y, si se regeneran, datos brutos (~2 GB) |
| Internet | Solo para instalar y para descargar datos | El dashboard funciona sin conexión una vez instalado |

Para comprobar lo que tienes instalado:

```bash
python --version
git --version
```

## Paso 1 · Clonar el repositorio { #clonar }

```bash
git clone https://github.com/mario-perez30/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos.git
cd Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos
```

## Paso 2 · Crear y activar el entorno virtual { #entorno }

El entorno virtual aísla las dependencias del proyecto del resto del sistema.

=== "Windows (PowerShell)"

    ```powershell
    python -m venv .venv
    .venv\Scripts\activate
    ```

    Si aparece un error de «ejecución de scripts deshabilitada», ejecuta una vez
    `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a activar.

=== "Linux y macOS"

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

Sabrás que está activado porque la línea de la terminal empieza por `(.venv)`. Hay que activarlo **cada vez** que abras una terminal nueva.

## Paso 3 · Instalar el paquete { #paquete }

```bash
pip install -e ".[dev]"
```

Instala el paquete `cpd` en modo editable con sus dependencias (pandas, scikit-learn, statsmodels, DuckDB, GeoPandas, Streamlit…) y las herramientas de desarrollo (pytest, ruff). Tarda unos minutos la primera vez.

| Variante | Comando | Para qué |
|---|---|---|
| Solo usar la plataforma | `pip install -e .` | Sin herramientas de desarrollo |
| Desarrollo | `pip install -e ".[dev]"` | Con tests y comprobación de estilo |
| Editar esta web | `pip install -e ".[docs]"` | Con MkDocs Material |

## Paso 4 · Comprobar la instalación { #comprobar }

```bash
pytest -m "not red"
```

Ejecuta los tests que no necesitan conexión. Si termina con todos en verde (`passed`), la instalación es correcta.

## Paso 5 · Abrir el dashboard { #abrir }

```bash
streamlit run app.py
```

Se abre solo en el navegador, en <http://localhost:8501>. La primera carga tarda unos segundos porque calcula la nota de los 8.132 municipios; después va al momento. Para cerrarlo, pulsa ++ctrl+c++ en la terminal.

!!! success "No hace falta nada más para ver el dashboard"
    El repositorio incluye las tablas procesadas (`data/processed/`) y los resultados de los modelos (`models/`). Sin el almacén DuckDB, que no se sube, el dashboard lee los mismos datos de los Parquet. Para regenerarlo todo, sigue con [Datos y modelos desde cero](datos.md); para aprender a usarlo, ve a [Usar el dashboard](dashboard.md).
