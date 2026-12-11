# Objetivos 1 a 3 · Fuentes, ETL y limpieza

## 1 · Identificar y recopilar las fuentes { #fuentes }

Se buscó, para cada variable del enunciado, una fuente **pública, gratuita y con cobertura nacional**. Si una fuente no daba un valor para los 8.132 municipios, se descartaba o se usaba solo como contexto. El resultado son 16 fuentes que se descargan solas con `python -m cpd descargar`:

| Bloque | Fuente | Qué aporta | Granularidad |
|---|---|---|---|
| Electricidad | **REE** (REData) | Demanda diaria desde 2011, mensual por comunidad desde 2015, cada 5 minutos desde 2019; precio horario desde 2014; % renovable por comunidad | Nacional, comunidad |
| Clima | **AEMET** OpenData | Temperatura de 18 estaciones (una por comunidad) y previsión a 7 días para el modelo de consumo; clima, humedad y viento de unas 900 estaciones para los municipios | Estación → municipio |
| Población | **INE**, **SEPE** | Municipios, padrón, edad, renta, salario, estudios, coste del agua; paro registrado | Municipio, comunidad |
| Contornos | **Eurostat GISCO** | Polígonos municipales (LAU 2024): superficie, centroide y mapa | Municipio |
| Conectividad | **SETID**, **PeeringDB** | Cobertura de fibra FTTH, 100 Mbps y 1 Gbps; puntos neutros de Internet y CPD existentes | Municipio, punto |
| Infraestructuras | **OpenStreetMap**, **OurAirports** | Subestaciones de 220 y 400 kV, salidas de autovía, puertos, suelo industrial, aeropuertos, CPD | Punto, polígono |
| Terreno | **Copernicus** DEM, **BOE** (NCSR-02) | Pendiente y % de terreno llano; aceleración sísmica | Ráster 90 m, municipio |
| Agua | **WRI Aqueduct** 4.0 | Estrés hídrico actual y a 2050, sequía, variabilidad | Subcuenca |
| Suelo | **MIVAU**, **MITECO** (SNCZI) | Precio del suelo urbano; zonas inundables a 100 años | Provincia, polígono |

Cada fuente, con su URL, su licencia, sus límites y sus particularidades, está en el [informe de origen de datos](../02_origen_datos.md) y en `data/FUENTES.md`. Las que se probaron y no se integraron (test de velocidad de la CNMC, Ookla, TeleGeography) también, con su motivo.

## 2 · Procesos ETL { #etl }

Cada fuente tiene su módulo en `src/cpd/etl/` con el mismo esquema: **extraer → transformar → validar → cargar**.

<!-- diagrama: etl | Las cuatro etapas de cada proceso ETL -->
```mermaid
flowchart LR
    A[API o fichero] -->|extraer<br/>troceado, caché, reintentos| B[data/raw<br/>respuesta original]
    B -->|transformar<br/>tipos, fechas, unión por código INE| C[tabla limpia]
    C -->|validar<br/>duplicados, huecos, rangos| D[data/processed<br/>Parquet]
    D -->|cargar| E[(DuckDB)]
```

Cada flecha es una etapa del mismo módulo. La extracción guarda la respuesta tal cual; la transformación la convierte en una tabla con tipos correctos y la clave del municipio; la validación decide si la tabla se acepta (`[OK]`) o hay que revisarla (`[REVISAR]`), y la carga la escribe en Parquet y, después, en DuckDB.

Decisiones de diseño:

- **Todo se une por el código INE del municipio** (`codigo_ine`). Los datos por punto (subestaciones, IXP, aeropuertos) se convierten en distancias desde el centroide de cada municipio; los de estación (AEMET) se asignan a la estación más cercana; los de subcuenca (Aqueduct), a la subcuenca que contiene el centroide; y los de comunidad o provincia se heredan.
- **La respuesta original se guarda siempre** en `data/raw/`. Los periodos cerrados no se vuelven a pedir, así que la segunda descarga solo trae lo nuevo y se puede reprocesar todo sin conexión.
- **Reintentos con espera exponencial**: REE corta las consultas largas, AEMET limita las peticiones por minuto y los servidores de OpenStreetMap se saturan. El ETL trocea, espera y reintenta, y si una fuente falla, avisa y sigue con las demás.
- **Una fuente que falta no rompe nada**: la nota y los costes ignoran los criterios sin datos y lo indican.

<!-- diagrama: datos-municipio | Cómo se lleva cada tipo de dato al municipio -->
```mermaid
flowchart LR
    P[Puntos<br/>subestaciones, IXP,<br/>aeropuertos, autovías] -->|distancia desde<br/>el centroide| M((Municipio<br/>código INE))
    E[Estaciones de AEMET] -->|la más cercana<br/>con datos| M
    S[Subcuencas<br/>de Aqueduct] -->|la que contiene<br/>el centroide| M
    R[Ráster del terreno<br/>de 90 m] -->|estadística dentro<br/>del contorno| M
    C[Comunidad<br/>o provincia] -->|se hereda| M
    T[Tablas del INE<br/>y del SEPE] -->|por el código INE| M
```

Las fuentes llegan en seis formas distintas y todas acaban en una fila por municipio. El diagrama muestra la regla que se aplica a cada una; las distancias son en línea recta y, para no penalizar a las islas, se puntúan en escala logarítmica.

**Tecnología.** `requests` para las APIs, **pandas** para las tablas, **GeoPandas** y Shapely para las distancias y los polígonos (en la proyección EPSG:3035, en metros), **rasterio** para el modelo del terreno y `pdfplumber` para la tabla sísmica del BOE, que solo existe en PDF.

**Por qué así.** Un módulo por fuente con la misma interfaz permite añadir o quitar fuentes sin tocar el resto, y probar cada una con datos simulados, sin red. Los tests de `tests/etl/` lo hacen en cada cambio.

## 3 · Limpiar, transformar y validar { #calidad }

Cada tabla pasa una validación automática antes de guardarse (`validar()` en cada módulo) y el resultado queda en `data/processed/validacion_electricidad.json`: filas, periodo, nulos, duplicados, huecos de calendario y valores fuera de rango.

Problemas reales que se encontraron y se corrigieron, todos con un test:

| Problema en la fuente | Solución |
|---|---|
| REE añade el día en curso, provisional e incompleto | Se recorta |
| REE da un error 502 permanente para la demanda de Melilla | Se avisa y se sigue; Melilla se incluye por otras fuentes |
| Demanda negativa de Cantabria en julio y agosto de 2026 | Se anula en la limpieza |
| Desde octubre de 2025 el precio es cuartohorario | Se agrega a la hora para tener una serie homogénea desde 2014 |
| Cambios de hora: días de 23 y 25 horas | Todo se guarda en UTC y se convierte a hora de Madrid para el análisis |
| PeeringDB sitúa los dos ESpanix (Madrid y Barcelona) en Guadalajara | Se corrigen sus coordenadas a mano: si no, falseaban la distancia de 3.500 municipios |
| El índice de estrés hídrico de Aqueduct se satura en 5 y empata a 1.783 municipios | Se calcula un índice sin tope a partir del ratio extracciones/recurso ([experimento](../experimentos/puntuacion.md#agua)) |
| Valores sin dato en municipios nuevos (creados hace menos de 10 años) | Puntúan con la nota neutra de 50 y se marca la variable que falta |

Las cifras de calidad de la última ejecución están en el [informe de análisis](../04_analisis_datos.md#41-calidad-de-los-datos).
