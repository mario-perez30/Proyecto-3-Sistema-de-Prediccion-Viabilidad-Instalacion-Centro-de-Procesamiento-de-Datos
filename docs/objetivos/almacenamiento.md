# Objetivo 4 · Data Lake y Data Warehouse

## Cómo se ha hecho { #capas }

El almacenamiento tiene tres capas, cada una con un propósito:

| Capa | Dónde | Formato | Para qué |
|---|---|---|---|
| **Data Lake, zona bruta** | `data/raw/` | JSON, CSV, XLSX, GeoJSON tal como llegan | Fuente de verdad local: permite auditar cada dato y reprocesar sin volver a descargar |
| **Data Lake, zona refinada** | `data/processed/` | Parquet | Una tabla limpia y validada por conjunto de datos, con tipos correctos y clave `codigo_ine` |
| **Data Warehouse** | `data/warehouse/cpd.duckdb` | DuckDB | Modelo en estrella para analizar con SQL; de él leen la nota, los costes, la validación y el dashboard |

```mermaid
flowchart LR
    subgraph Lake[Data Lake]
        R[raw<br/>original] --> P[processed<br/>Parquet]
    end
    P -->|python -m cpd warehouse| W[(cpd.duckdb<br/>estrella)]
    W -->|vw_indicadores_municipio| N[nota, costes,<br/>validación, dashboard]
```

### Modelo en estrella { #estrella }

- **Dimensiones**: `dim_fecha` (calendario con festivos), `dim_territorio` (España, 19 comunidades y 52 provincias), `dim_municipio` (8.132 municipios con su jerarquía) y `dim_cpd_existente` (145 CPD reales).
- **Hechos eléctricos**: demanda diaria, mensual por comunidad y horaria; precio horario; temperatura diaria.
- **Hechos municipales**: clima, transporte, conectividad, infraestructura, relieve, sismicidad, agua, demografía e inundación, todos con clave `codigo_ine`.
- **Hechos por comunidad y provincia**: renovables, salario y estudios, precio del suelo.
- **Vistas**: precio diario, demanda mensual, punta diaria y `vw_indicadores_municipio`, que reúne en una fila todos los indicadores de cada municipio.

Las claves primarias y foráneas, las restricciones `NOT NULL` y `CHECK` y el detalle de cada tabla están en el [informe de almacenamiento](../03_almacenamiento.md). La carga es **idempotente**: se rehace desde cero, así que repetirla nunca duplica datos.

## Tecnología y por qué { #por-que }

| Elección | Motivo |
|---|---|
| **Parquet** para el lago | Columnar y comprimido: ocupa entre 5 y 10 veces menos que CSV, conserva los tipos (fechas con zona horaria, decimales) y se leen solo las columnas necesarias |
| **DuckDB** para el almacén | Base de datos analítica en un solo fichero, sin servidor que instalar ni mantener. SQL estándar con motor vectorizado: una agregación sobre las 113.000 horas de precio tarda milisegundos. Lee Parquet directamente y funciona igual en Windows, Linux y la integración continua |
| Modelo **en estrella** | Separa lo que se mide (hechos) de cómo se filtra (fecha, territorio, municipio): las consultas son sencillas y añadir una fuente es añadir un hecho |
| **Sin servidor** | El volumen del proyecto (unos GB) no justifica PostgreSQL ni un clúster Spark; la arquitectura permite migrar a ellos si creciera |

## Una sola fuente de verdad { #fuente-unica }

Al principio, cada parte del proyecto (nota, costes, validación, dashboard) unía las tablas por su cuenta y el almacén no lo leía nadie. Desde la decisión I18, **todas leen la misma vista del almacén**, `vw_indicadores_municipio`, y un test comprueba que da la misma tabla que la unión en pandas. Si el almacén falta o es más antiguo que algún Parquet, la plataforma avisa y lee los Parquet, para no servir datos desfasados.

!!! info "Qué hay en el repositorio"
    Para que el dashboard funcione nada más clonar, el repositorio incluye la zona refinada (`data/processed/`, unos 14 MB de datos públicos) y los resultados de los modelos (`models/`). La zona bruta (unos 2 GB) y el almacén DuckDB se regeneran con el [pipeline completo](../manual/datos.md).
