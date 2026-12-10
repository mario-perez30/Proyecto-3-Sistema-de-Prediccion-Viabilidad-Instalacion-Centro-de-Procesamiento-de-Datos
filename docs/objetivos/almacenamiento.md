# Objetivo 4 · Data Lake y Data Warehouse

## Cómo se ha hecho { #capas }

El almacenamiento tiene tres capas, cada una con un propósito:

| Capa | Dónde | Formato | Para qué |
|---|---|---|---|
| **Data Lake, zona bruta** | `data/raw/` | JSON, CSV, XLSX, GeoJSON tal como llegan | Fuente de verdad local: permite auditar cada dato y reprocesar sin volver a descargar |
| **Data Lake, zona refinada** | `data/processed/` | Parquet | Una tabla limpia y validada por conjunto de datos, con tipos correctos y clave `codigo_ine` |
| **Data Warehouse** | `data/warehouse/cpd.duckdb` | DuckDB | Modelo en estrella para analizar con SQL; de él leen la nota, los costes, la validación y el dashboard |

<!-- diagrama: capas | Las tres capas del almacenamiento -->
```mermaid
flowchart LR
    subgraph Lake[Data Lake]
        R[raw<br/>original] --> P[processed<br/>Parquet]
    end
    P -->|python -m cpd warehouse| W[(cpd.duckdb<br/>estrella)]
    W -->|vw_indicadores_municipio| N[nota, costes,<br/>validación, dashboard]
```

Los datos solo avanzan hacia la derecha: la zona bruta nunca se modifica, la refinada se rehace desde la bruta y el almacén desde la refinada. Así, cualquier capa se puede regenerar a partir de la anterior.

### Modelo en estrella { #estrella }

El almacén tiene dos estrellas que comparten la dimensión de territorio: una para las series eléctricas, con el tiempo en el centro, y otra para los municipios.

<!-- diagrama: estrella-electrica | Estrella de las series eléctricas: hechos alrededor de la fecha y el territorio -->
```mermaid
flowchart LR
    F[(dim_fecha<br/>día, mes, festivo)]
    T[(dim_territorio<br/>España, comunidades,<br/>provincias)]
    DD[fact_demanda_diaria<br/>MWh por día] --- F
    DD --- T
    DM[fact_demanda_mensual<br/>MWh por mes y comunidad] --- F
    DM --- T
    PH[fact_precio_horario<br/>€/MWh por hora] --- F
    TD[fact_temperatura_diaria<br/>°C y grados-día] --- F
    TD --- T
    DH[fact_demanda_horaria<br/>MW por hora, desde 2019] --- F
```

<!-- diagrama: estrella-municipal | Estrella de los municipios: una fila de cada hecho por municipio -->
```mermaid
flowchart LR
    T[(dim_territorio)] --- M[(dim_municipio<br/>8.132 municipios,<br/>código INE)]
    M --- C[fact_clima_municipio]
    M --- CO[fact_conectividad_municipio]
    M --- I[fact_infraestructura_municipio]
    M --- A[fact_agua_municipio]
    M --- R[fact_relieve y<br/>fact_sismicidad]
    M --- D[fact_demografia_municipio]
    T --- RE[fact_renovables_ccaa<br/>fact_socioeconomia_ccaa<br/>fact_suelo_provincia]
    M -.->|vw_indicadores_municipio| V[Una fila por municipio<br/>con todo]
```

Las cajas redondeadas son **dimensiones** (por dónde se filtra) y las rectangulares, **hechos** (lo que se mide). En la estrella eléctrica, cada hecho cuelga de la fecha y, si distingue territorios, también del territorio; el precio y la demanda horaria son de todo el sistema y solo cuelgan de la fecha. En la municipal, cada hecho tiene una fila por municipio con la clave `codigo_ine`, y los datos de comunidad o provincia cuelgan del territorio. La vista `vw_indicadores_municipio` lo junta todo en una sola fila por municipio. La lista completa de tablas y columnas está en el [informe de almacenamiento](../03_almacenamiento.md).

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
