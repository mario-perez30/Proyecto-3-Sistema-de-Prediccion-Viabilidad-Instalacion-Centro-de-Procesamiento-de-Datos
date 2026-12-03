# 9. Gestión del proyecto y control de versiones

## 9.1 Equipo

| Miembro | Usuario GitHub | Responsabilidad |
|---|---|---|
| Mario Pérez | `mario-perez30` | Predicción del consumo y del precio de la electricidad; infraestructura del repositorio |
| Arnau Higueras | — | Datos territoriales (conectividad, red eléctrica, relieve, sismicidad, agua), modelo de costes CAPEX/OPEX, validación con CPD reales y mapa del dashboard |

## 9.2 Repositorio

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

## 9.3 Flujo de ramas

Se sigue un flujo tipo *Git Flow* simplificado:

```
main ─────────────────────────────────●───────────── versiones entregables (v0.1.0, v1.0.0)
                                     ╱
desarrollo ──●────●────●────●────●──●──────────────── integración (todo entra por Pull Request)
              ╲  ╱ ╲  ╱ ╲  ╱ ╲  ╱
feature/...    ●    ●    ●    ●                       una rama por funcionalidad
```

| Rama | Uso |
|---|---|
| `main` | Versión estable y entregable. Solo recibe merges desde `desarrollo` y se etiqueta. |
| `desarrollo` | Rama de integración y **rama por defecto** del repositorio (los PR apuntan a ella sin elegirla). Siempre debe pasar la CI. |
| `feature/<tema>` | Funcionalidad nueva (`feature/etl-electricidad`, `feature/prediccion-consumo`) |
| `fix/<tema>` | Corrección de errores |
| `docs/<tema>` | Documentación |
| `chore/<tema>` | Configuración, CI, mantenimiento |

Reglas:

1. Nadie hace push directo a `main` ni a `desarrollo`.
2. Cada cambio entra por **Pull Request** con la plantilla rellenada (qué cambia, cómo se ha probado, checklist).
3. La **CI tiene que estar en verde** y otro miembro debe aprobar el PR.
4. Se integra con *squash and merge* para mantener un historial limpio y se borra la rama.

### Protección de ramas recomendada en GitHub

*Settings → Branches → Add branch ruleset* para `main` y `desarrollo`:

- Require a pull request before merging (1 aprobación).
- Require status checks to pass: `Estilo (ruff)` y `Tests (Python 3.11/3.12/3.13)`.
- Block force pushes.

## 9.4 Mensajes de commit

Formato *Conventional Commits* en español: `tipo(ámbito): resumen en imperativo`.

| Tipo | Uso |
|---|---|
| `feat` | Funcionalidad nueva |
| `fix` | Corrección |
| `docs` | Documentación |
| `test` | Tests |
| `refactor` | Cambio interno sin cambiar el comportamiento |
| `chore` / `ci` | Configuración, dependencias, CI |

## 9.5 Comprobaciones automáticas

| Comprobación | Herramienta | Cuándo |
|---|---|---|
| Estilo y errores estáticos | `ruff check`, `ruff format --check` | Cada PR y push |
| Tests unitarios y de integración | `pytest` (Python 3.11, 3.12, 3.13) | Cada PR y push |
| Cobertura | `pytest-cov` (informe descargable en la CI) | Cada PR y push |
| Calidad de los datos | Informe de validación del ETL | Cada descarga |
| Calidad de los modelos | Backtesting frente a modelos de referencia | Cada entrenamiento |

## 9.6 Historial de integración

| PR | Rama | Contenido |
|---|---|---|
| 1 | `chore/estructura-repo` | Paquete, configuración, CI, plantillas, normas de contribución |
| 2 | `feature/etl-electricidad` | Cliente REE, ETL de demanda y precios, validación, Data Warehouse |
| 3 | `feature/prediccion-consumo` | Variables temporales, backtesting, modelos de consumo |
| 4 | `feature/prediccion-precio` | Modelos de precio, perfil horario, coste del CPD |
| 5 | `docs/documentacion-entrega` | Documentación de entrega y generador del documento Word |
| 6 | `ci/acciones-node24` | Acciones de la CI a versiones con Node 24 |
| 7 | `feature/temperatura-aemet` | Temperatura de AEMET (ETL, previsión a 7 días y modelo de consumo) |
| 8 | `feature/etl-demanda-horaria` | Demanda horaria peninsular y potencia punta desde 2019 |
| 9 | `feature/modelo-punta` | Modelo de potencia punta y comparación con REE |
| 10 | `docs/demanda-horaria` | Documentación de la demanda horaria y de la punta |
| 11 | `feature/etl-municipios` | Municipios del INE con población, superficie y coordenadas |
| 12 | `feature/etl-clima-municipal` | Clima reciente de cada municipio con todas las estaciones de AEMET |
| 13 | `feature/puntuacion` | Puntuación multicriterio de viabilidad y validación con CPD reales |
| 14 | `docs/puntuacion` | Documentación de la puntuación |
| 15 | `feature/dashboard` | Dashboard Streamlit y simulador |
| 16 | `docs/dashboard` | Documentación del dashboard (huecos para la conectividad) |

| 17 | `feature/integracion-arnau` | Integración del trabajo de Arnau Higueras: ETL territoriales, costes, validación, mapa y documentación |

Desde el PR 7 se sigue la regla de **una rama y un PR por implementación** (datos, modelo y documentación por separado). Si una rama depende de otra, primero se fusiona la base y la siguiente se crea desde `desarrollo` actualizado; así se evitan las ramas apiladas.

## 9.7 Integración del trabajo de Arnau Higueras

Arnau desarrolló en su propio repositorio (`p3-planificacion-cpd`, paquete `p3_planificacion_cpd`, capas bronze/silver/gold, YAML en `config/`, web MkDocs y `uv`) un módulo de datos territoriales, un modelo de costes y una validación. La integración, en la rama `feature/integracion-arnau` creada desde `desarrollo`, **adapta ese trabajo a la arquitectura de Mario** (paquete `cpd`, zonas `raw` y `processed`, DuckDB, constantes en el código) y descarta lo que ya estaba resuelto o chocaba con ella.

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

### Qué se adaptó

| Componente de Arnau | Dónde queda | Cambios |
|---|---|---|
| Ingesta y limpieza de conectividad, subestaciones, puertos, suelo industrial, relieve, sismicidad, agua, renovables, salario, estudios y precio del suelo | `src/cpd/etl/` (`conectividad`, `infraestructura`, `relieve`, `sismicidad`, `agua`, `renovables`, `socioeconomia`) | Un módulo por fuente con `descargar` y `ejecutar()`; escriben `data/processed/*.parquet` con la clave `codigo_ine` de Mario y las 8.132 filas. La caché y los reintentos usan `cpd.etl.descargas` |
| Mapa simplificado | `etl/geometrias.py` | Mismo método (simplificación topológica de 300 m), partiendo del GeoJSON de GISCO que Mario ya descargaba |
| Unión de indicadores (`silver/indicadores`) | `cpd/territorio.py` | Una tabla por municipio que leen la puntuación, los costes, la validación y el dashboard |
| Variables de las dimensiones de la nota | `CRITERIOS` en `cpd/viabilidad.py` | Entran como criterios dentro de las dimensiones de Mario; los pesos entre dimensiones no cambian |
| M2 CAPEX y OPEX | `src/cpd/costes/` | Los supuestos de `config/costes.yaml` pasan a constantes con nombre; el precio eléctrico es el de Mario; el PUE y el WUE usan los grados-día de refrigeración de Mario |
| M4 validación con CPD reales | `src/cpd/validacion/` | Parámetros en un `dataclass`; el contraste usa la puntuación 0-100 de Mario |
| Mapa clicable y ficha de costes | `dashboard_mapa.py`, `mapa.py`, `ficha_costes.py` | Pestaña nueva «Mapa», con el panel de costes en la barra lateral |
| Almacén DuckDB de Arnau | `cpd/warehouse.py` | Seis tablas de hechos nuevas dentro del esquema en estrella de Mario |

### Qué se descartó y por qué

| Descartado | Motivo |
|---|---|
| Nota de viabilidad 1-10 (M1) y sus pesos «CPD grande» | Ya existe la puntuación 0-100 de Mario, aprobada por el profesorado; tener dos notas confundiría al usuario. Las variables de M1 se aprovechan como criterios de la de Mario |
| Previsión del precio eléctrico (M3) | Mario ya tiene un modelo de precio validado con backtesting; M2 usa su previsión mensual |
| Municipios, población, clima (AEMET), demanda y precios de REE, salida de autovía y aeropuerto, población a 50 km | Ya los descargaba y procesaba Mario; no se duplican |
| MkDocs, `uv`, `mkdocs.yml` | La documentación oficial es la de `docs/` en Markdown con el generador de Word; el entorno es `pip` + `pyproject.toml` |
| Ficheros YAML de `config/` | Mario no usa YAML: los supuestos pasan a constantes con nombre en los módulos |
| Capas bronze/silver/gold y `data/almacen.duckdb` | Se mantienen `raw`, `processed` y `data/warehouse/cpd.duckdb` |
| Descargas de la CNMC, Ookla y TeleGeography | No dan una cifra para los 8.132 municipios o tienen una licencia restrictiva (ver `data/FUENTES.md`) |
| EDA de Arnau (correlaciones, comparación con CPD) | Sus cifras eran de su versión de los datos; hay que recalcularlas con las tablas actuales (pendiente) |

### Decisiones de la integración

| Id | Decisión | Motivo |
|---|---|---|
| I01 | Mandan la arquitectura y las convenciones de Mario | Es la versión aprobada por el profesorado y la que ya tiene CI y documentación de entrega |
| I02 | Las variables de Arnau entran como criterios dentro de las dimensiones de Mario, sin tocar `PESOS_DIMENSION` | Se conserva la validación ya hecha; conectividad y agua pasan de pendientes a calculadas |
| I03 | En energía y suelo, las variables de Mario conservan su proporción y pasan a pesar el 40 % de la dimensión | Evita que las variables nuevas desplacen del todo a las existentes |
| I04 | Si una tabla territorial falta, sus criterios se ignoran en lugar de fallar | Permite ejecutar la plataforma por partes y descargar solo lo que se necesita |
| I05 | `cpd.territorio.cargar_indicadores()` es la única entrada de puntuación, costes, validación y dashboard | Todos ven los mismos datos y se evitan desajustes |
| I06 | Melilla no tiene fila en `fact_renovables_ccaa` | `dim_territorio` de Mario no la incluye; se deja como mejora |
| I07 | Las cifras de puntuación, costes y validación no son definitivas hasta descargar el clima (AEMET) | El PUE de los costes y una dimensión entera de la puntuación dependen de él |
| I08 | La bitácora de Arnau se conserva íntegra en `docs/10_bitacora_arnau.md` | Trazabilidad de decisiones; no se reescribe para no perder el motivo original |
| I09 | El consumo del CPD sobre la demanda de su comunidad se puntúa con escala absoluta: 100 con 0 % y 0 con un 25 % o más (`PESO_RED_MAXIMO_PCT`) | Con min-max, multiplicar el consumo por una constante no cambiaba ninguna nota: la potencia del panel no influía en la puntuación (ranking idéntico con 5, 50 y 300 MW). Ahora sí influye, aunque poco porque la variable pesa el 2,4 % del total (50 → 300 MW: −1,0 puntos de media, −2 como máximo; el top 10 no cambia). El 25 % es un umbral razonado, no medido. Descartado: escala logarítmica o subir el peso de la variable sin validarlo |
| I10 | La validación de la nota cuenta cada municipio una vez y se mide con ROC-AUC, intervalo bootstrap y una referencia de población en tres conjuntos: grandes operadores (principal), todos y solo OpenStreetMap no vistos (`cpd.fiabilidad`) | Contando CPD, Madrid pesaba tantas veces como CPD tiene (percentil mediano 91,0 por CPD frente a 88,7 por municipio) y sin referencia no se veía que la población sola separa igual o mejor (AUC 0,89 frente a 0,90 en grandes operadores; 0,78 frente a 0,60 en no vistos). Los CPD de OSM no se usan para reajustar pesos. Descartado: quitar la validación por percentiles (la usan el dashboard y la CLI) |
| I11 | La nota que ve el usuario es de 1 a 10 en medios puntos (`viabilidad.calificacion`, lineal desde la puntuación 0-100) y el puesto va con su rango p05-p95 si cambian los pesos (`estabilidad.anadir_a_tabla`) en el ranking y en la ficha | El enunciado pide una nota de 1 a 10 y entre el puesto 10 y el 50 hay solo 3,8 puntos: un decimal sobre 100 aparentaba una precisión que no hay. La puntuación 0-100 sigue en la tabla, el CSV y la validación. Descartado: reescalar por percentiles (la nota dependería aún más de los candidatos) y redondear a enteros (los diez primeros quedarían casi todos empatados en 8) |
| I12 | Rediseño del dashboard: estilo «Aurora» (fondo oscuro con degradados violeta y cian, tarjetas de cristal), una sola página con portada y cinco secciones numeradas, mapa en semáforo con modo daltónico, un solo mapa con los CPD reales como opción y animaciones solo con CSS (`cpd.estilo`) | El usuario quería que pareciera una web actual, moderna y dinámica; se mantiene Streamlit por el plazo de la defensa (12/12). Diseño y plan en `docs/superpowers/` | Descartados: una web aparte con API (5-7 días y reemplazaba el dashboard), mantener las pestañas, las escalas de color «Aurora» y «Atardecer» para el mapa, y JavaScript que toque el DOM de Streamlit (frágil). El centrado automático en la zona elegida se pierde con el mapa del ranking |

### Decisiones de la bitácora de Arnau que siguen vigentes

Las identifica el número `D..` de [la bitácora](10_bitacora_arnau.md).

| Grupo | Decisiones | Resumen |
|---|---|---|
| Conectividad | D26, D27, D46-D49, D104, D107, D108, D109 | PeeringDB para los IXP, situados en la media de sus centros de datos; corregir las coordenadas de ESpanix y no las de IXPlay; cobertura SETID por municipio con FTTH, 100 Mbps y 1 Gbps del último año |
| Red eléctrica, puertos y suelo | D78-D85, D90 | OpenStreetMap vía Overpass; subestaciones por voltaje máximo (220 y 400 kV); puertos sin deportivos; suelo industrial como % del municipio con los solapes unidos |
| Relieve y sismicidad | D58-D60, D91, D92, D95-D97, D125, D130 | Copernicus DEM GLO-90 con pendiente de Horn a ~180 m; anejo 1 de la NCSR-02 emparejado por provincia y nombre normalizado, con alias manuales; tramos sísmicos de la norma |
| Agua | D35, D36, D93, D94 | WRI Aqueduct 4.0 en lugar de WEI+ de la AEMA; valor de la subcuenca del centroide o la más cercana; estrés actual y a 2050 |
| Datos por comunidad y provincia | D30-D32, D50-D52, D65-D69, D101-D103 | INE (salario, estudios, coste del agua), REE (renovable por comunidad) y MIVAU (precio del suelo urbano); imputación de Ceuta y Melilla |
| Costes (M2) | D06, D07, D155, D157-D163, D164, D174, D175, D177, D181 | Modelo paramétrico *bottom-up* sin ML; compra o alquiler; conexión según la potencia; escenario de crisis tipo 2022; bandas bajo-alto con el precio inferior y superior |
| Validación (M4) | D137, D144-D151 | Etiqueta `hay_cpd`; validación espacial por comunidad con repeticiones, PR-AUC agrupado, sensibilidad sin gran ciudad y SHAP; resultado sin maquillar |
| Dashboard | D25, D178 | Mapa simplificado a 300 m; pydeck con selección por clic |

### Decisiones de la bitácora de Arnau que dejan de aplicar

| Grupo | Decisiones | Por qué dejan de aplicar |
|---|---|---|
| Rehacer el proyecto, nota 1-10, pesos y M1 | D01-D03, D126-D134, D152-D154 | Sustituidas por la puntuación 0-100 de Mario |
| Configuración y herramientas | D10, D12-D14, D16, D20, D34, D61, D127, D180 | Dependen de los YAML de `config/`, MkDocs y `uv` |
| Capas y almacén propios | D21-D24, D98, D100, D110-D119, D156 | Mario ya tiene municipios y almacén; solo se añaden tablas |
| Clima de AEMET | D39-D45, D71-D75, D105, D106, D118, D120-D122 | El clima es el de Mario (`etl/aemet.py` y `clima_municipal.py`) |
| Demanda y precios de REE, municipios y población | D29, D53-D57, D63, D64 | Los descarga Mario; Arnau solo aportó la cuota renovable |
| Previsión del precio eléctrico (M3) | D166-D173 | Se usa el modelo de Mario |
| EDA de Arnau | D135, D136, D138-D143 | Hay que recalcularlo sobre las tablas actuales |
| Dashboard de Arnau | D179 | La nota se recalcula con la puntuación de Mario y los costes con `cpd.costes` |
