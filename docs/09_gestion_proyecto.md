> 🌐 **Castellano** · [English](en/09_gestion_proyecto.md) · [Català](ca/09_gestion_proyecto.md)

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
├── docs/                 Web de documentación (MkDocs) e informes
├── models/               Modelos, métricas y previsiones
├── scripts/              Utilidades (informe de análisis, web de documentación, Word)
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

Hasta el 30-11-2026 se siguió un flujo tipo *Git Flow* simplificado (`feature/* → desarrollo → main`). La integración final (PR #21, 10-12-2026) entró directamente en `main` y, desde el 11-12-2026, **`main` es la rama por defecto y la única de integración**; `desarrollo` se conserva sin uso como registro histórico:

```
main ──●────●────●────●────●────●─────────── versión entregable (todo entra por Pull Request)
        ╲  ╱ ╲  ╱ ╲  ╱ ╲  ╱ ╲  ╱
ramas    ●    ●    ●    ●    ●               una rama por implementación
```

| Rama | Uso |
|---|---|
| `main` | Rama por defecto, de integración y entregable. Todos los PR apuntan a ella, siempre debe pasar la CI y las entregas se etiquetan (`v1.0.0`). |
| `desarrollo` | Rama de integración hasta el 30-11-2026 (PR #1 a #19). Se conserva sin uso. |
| `feature/<tema>` | Funcionalidad nueva (`feature/etl-electricidad`, `feature/prediccion-consumo`) |
| `fix/<tema>` | Corrección de errores |
| `docs/<tema>` | Documentación |
| `chore/<tema>` | Configuración, CI, mantenimiento |

Reglas:

1. Nadie hace push directo a `main`.
2. Cada cambio entra por **Pull Request** con la plantilla rellenada (qué cambia, cómo se ha probado, checklist).
3. La **CI tiene que estar en verde** y otro miembro debe aprobar el PR.
4. Se integra con *squash and merge* para mantener un historial limpio y se borra la rama.

### Protección de ramas recomendada en GitHub

*Settings → Branches → Add branch ruleset* para `main`:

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

<!-- diagrama: inf-integracion | Integración del trabajo de Arnau en la plataforma -->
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
| I12 | Rediseño del dashboard: estilo «Aurora» (fondo oscuro con degradados violeta y cian, tarjetas de cristal), una sola página con portada y cinco secciones numeradas, mapa en semáforo con modo daltónico, un solo mapa con los CPD reales como opción y animaciones solo con CSS (`cpd.estilo`) | El usuario quería que pareciera una web actual, moderna y dinámica; se mantiene Streamlit por el plazo de la defensa (12/12). Diseño y plan en `docs/superpowers/`. Descartados: una web aparte con API (5-7 días y reemplazaba el dashboard), mantener las pestañas, las escalas de color «Aurora» y «Atardecer» para el mapa, y JavaScript que toque el DOM de Streamlit (frágil). El centrado automático en la zona elegida se pierde con el mapa del ranking |
| I13 | Barra lateral con lo esencial a la vista (tamaño de referencia, potencia TI y zona) y el resto en cuatro bloques plegados (detalles técnicos, costes, filtros y pesos, con botón para restablecerlos); los peajes pasan a la sección 03 y el modo daltónico junto al mapa | Tenía 23 controles abiertos a la vez y había que bajar mucho para llegar a los pesos; los peajes solo afectan al simulador. Decisión del usuario tras la valoración de los controles. No se elimina ninguna opción ni cambia ningún cálculo. Se corrige de paso el aviso «Pendientes de datos: .» que salía vacío. Queda pendiente que el PUE no se ajusta al elegir la refrigeración |
| I14 | Dashboard para el usuario final: sin las secciones de energía y calidad de los modelos; selector de idioma (castellano, inglés y catalán) con catálogo `cpd.traducciones` y números en el formato de cada idioma; el PUE salta al típico de la refrigeración elegida (`ficha_costes.pue_de_refrigeracion`), y el PUE inicial pasa de 1,3 a 1,50 (aire); CPD reales en rosa Aurora (#f472b6) con borde blanco | Petición del usuario: el dashboard es para el usuario final, y el PUE y la refrigeración podían contradecirse (inmersión con PUE 1,3). El rosa no está en el semáforo ni en viridis y se ve sobre el fondo oscuro, donde el negro se perdía. Un test exige traducción en inglés y catalán de todo texto del código. Los desplegables traducidos llevan una clave por idioma para no mostrar la etiqueta antigua. Con el PUE inicial de 1,50 la nota por defecto cambia ligeramente (peso del CPD en la red). Descartado: traducir nombres de municipios y provincias |
| I15 | Documentación traducida al inglés (`docs/en/`) y al catalán (`docs/ca/`): los 11 documentos con el mismo nombre, enlaces de idioma en la primera línea de cada uno y en el README; el Word de entrega se sigue generando solo desde el castellano (`generar_docx.py` salta la línea de idiomas) | Petición del usuario, a juego con el selector de idioma del dashboard (I14). Mismos nombres de archivo para que los enlaces entre documentos no cambien. Los textos de la interfaz usan los del catálogo `cpd.traducciones`. Descartado: traducir los nombres de municipios, comunidades, fuentes y el código. El castellano es la versión de referencia: cada cambio en un documento debe llevarse a sus dos traducciones |
| I16 | Dashboard que responde a más preguntas del enunciado: la ficha del mapa muestra el **retorno de la inversión** (ROI y años de recuperación, con un ingreso todo incluido de 220 €/kW/mes editable en «Costes»), la **energía y el agua al año** y el **dimensionamiento** (parcela, racks, servidores y plantilla); el simulador vuelve a mostrar la **demanda eléctrica nacional a 10 años**, con y sin el CPD, y su coste de la energía y su huella pasan a ser los del modelo de costes (M2) | La valoración frente al enunciado del 08-12-2026 encontró dos preguntas sin respuesta en el dashboard (demanda a 10 años y retorno de la inversión, aunque los modelos las calculaban) y dos costes de energía distintos para el mismo municipio: la ficha sumaba 18 €/MWh de peajes y corregía el PUE por el clima, y el simulador usaba 0 € y el PUE nominal. Se quita el campo de peajes del simulador: una sola fuente de verdad. El ingreso incluye la energía porque el OPEX la incluye (con 140 €/kW/mes, el alquiler sin energía, nunca se recuperaría) |
| I17 | El dashboard muestra el **parecido al mercado** del modelo de aprendizaje automático (M4) en la ficha y en el ranking: el percentil de la probabilidad fuera de muestra del Random Forest con partición espacial, guardada por `python -m cpd validar` en `models/validacion/probabilidad_municipios.csv` (`cpd.mercado`). La ficha lo cruza con la nota (nota ≥ 7 y parecido ≥ 90: zona consolidada; nota alta y parecido menor: posible oportunidad). La calificación 1-10 y la estabilidad del ranking se excluyen como variables del clasificador | El enunciado pide predecir la viabilidad con aprendizaje automático y M4 solo validaba desde fuera. Se muestra junto a la nota y no mezclado con ella porque miden cosas distintas (idoneidad del sitio frente a ubicación del mercado, sección 4.13) y porque la nota no supera a la población frente a los CPD no usados para ajustar los pesos (sección 4.15). Se usa la probabilidad fuera de muestra para que el modelo no «recuerde» los municipios con los que se entrenó. Al regenerarla se vio que la calificación 1-10 entraba como variable: era una fuga y se excluyó. El umbral de 90 es el que supera el 90 % de los municipios con CPD |
| I18 | La puntuación, los costes, la validación y el dashboard leen los indicadores del **Data Warehouse** (vista `vw_indicadores_municipio`) y la demanda por comunidad de `fact_demanda_mensual`. El almacén carga también la socioeconomía, el precio del suelo y del agua y los CPD existentes, y `dim_territorio` incluye las provincias y Melilla. Si el almacén falta o es anterior a algún Parquet, se avisa y se leen los Parquet | La valoración frente al enunciado señaló que el almacén en estrella no lo leía nadie y le faltaban tablas. La vista reproduce la unión que hacía `cpd.territorio` en pandas y un test comprueba que dan la misma tabla (en los datos reales, idénticas también en tipos). La comprobación de fechas evita servir datos desfasados si se regenera un Parquet sin recargar el almacén. Al cargarlo todo apareció un fallo: Melilla no estaba en `dim_territorio` porque las comunidades salían solo de la demanda de REE, así que perdía su % renovable |
| I19 | Variables nuevas por municipio: **humedad media, viento medio y racha máxima** (AEMET, de la estación más cercana que mide cada una), **edad media, % de menores de 18 y de 65 o más y renta neta por persona** (INE, Atlas de Distribución de Renta), **paro registrado** y su % sobre la población de 18 a 64 años (SEPE) y **% de superficie inundable a 100 años** (SNCZI, preparado a falta de la descarga manual). Están en el almacén, en la tabla de indicadores y en un bloque «Contexto del municipio» de la ficha; **no entran en la nota ni en M4** | Eran huecos del enunciado señalados en la valoración (envejecimiento, paro, humedad, viento, inundación). No se meten en la nota porque los pesos se aprobaron en el Gate 2 y cambiarlos a días de la defensa movería todo el ranking sin una validación que lo respalde. En M4 se probaron: el PR-AUC espacial del Random Forest bajó de 0,274 a 0,255 y el mejor modelo pasaba a ser la logística (el paro absoluto repite el tamaño urbano), así que se excluyen con ese motivo. La descarga del SNCZI pide CAPTCHA y no se automatiza: el ETL avisa y el indicador queda pendiente hasta que se dejen los ZIP en `data/raw/snczi` |
| I20 | Tres **requisitos del CPD** en la barra lateral, que excluyen municipios: **renovable mínima** de la comunidad (%), **latencia máxima** de ida y vuelta al punto neutro más cercano (ms; la distancia en línea recta × 1,5 de recorrido del cable, a 200 km/ms) y **WUE máximo** (L/kWh, estimado con la refrigeración elegida y el calor del municipio, el mismo cálculo que el modelo de costes). Vacíos no excluyen nada, y un municipio sin el dato tampoco. Si no queda ningún candidato, el dashboard avisa y dice cuántos municipios quita cada filtro por sí solo | El enunciado pide configurar el CPD con sus requisitos y antes solo se podía elegir tamaño, PUE y refrigeración. Se tratan como **filtros** y no como pesos porque son condiciones de sí o no del cliente, y así la nota de los que pasan no cambia. Con 0 candidatos la página fallaba con un error; ahora explica qué filtro relajar. La latencia es una estimación física (la ruta real del cable no se conoce), por eso se explica en la ayuda |
| I21 | Portada solo con título y subtítulo: se quitan las tres cifras (candidatos, mejor nota y municipios con CPD) y la barra de navegación fija. El número de **candidatos** pasa a estar **justo encima del mapa**, y los filtros de habitantes (del municipio y a 50 km) empiezan en **0** | Lo pidió el usuario: la portada quedaba recargada y las secciones se recorren bajando. El número de candidatos importa sobre todo al mirar el mapa, que es donde se ve el efecto de los filtros. Con los filtros a 0 se ven todos los municipios de entrada y cada usuario sube el mínimo que necesite. La validación M4 y la línea de comandos siguen usando sus propios mínimos (5.000 y 100.000) |
| I22 | La ficha se compacta: nota y puesto en una fila, el parecido al mercado en una línea con su lectura, sin el rango de puestos si cambian los pesos, y el radar con márgenes para que se vean los siete ejes (antes se cortaba «Suelo») y sin las cifras del eje radial. Se quitan los **pesos de la barra lateral**: la nota usa siempre los del Gate 2. La tabla del ranking muestra **siempre los 150 mejores**, sin «Puestos si cambian los pesos», «Prob. top 10» ni «Parecido al mercado», y se puede descargar en CSV la de los 150 o la de todos los municipios | Lo pidió el usuario: había que bajar mucho para ver toda la ficha y el radar no se veía entero. Con pesos fijos la nota es la misma para todos los usuarios y coincide con la validada en M4; como ya no cambian, el análisis de estabilidad ante los pesos sigue en la memoria (sección 4.9) pero deja de calcularse en el dashboard, que va más rápido. El parecido al mercado sigue en la ficha de cada municipio |
| I23 | Los costes del municipio elegido (CAPEX, OPEX, coste de la vida útil, CO₂, partidas, OPEX año a año, retorno y recursos) pasan de la columna de la ficha a **debajo del mapa, a todo el ancho**: cuatro cifras en una fila, los tres gráficos en otra y el retorno junto a los recursos. También se quita el cuadro de candidatos de encima del mapa (I21): el número sigue en los indicadores del ranking | Lo pidió el usuario. En la columna estrecha de la ficha los costes obligaban a bajar mucho y los gráficos quedaban pequeños; a todo el ancho se leen de un vistazo y la ficha de la derecha queda solo con la nota y su explicación |
| I24 | Mapa con una sola vista: las **Canarias** se dibujan desplazadas en un **recuadro abajo a la izquierda** (como en los mapas del INE; el recuadro tapa la costa de Marruecos, que no se analiza), y se quita el selector «Vista» (Península y Baleares, Canarias o España completa). El mapa tiene un **zoom mínimo** y **límites**: no se puede alejar más allá de España ni arrastrar por el resto del mundo. Los CPD reales de Canarias también se dibujan en el recuadro | Lo pidió el usuario: se podía alejar hasta ver el mundo entero y para ver Canarias había que cambiar de vista. Se usa el desplazamiento de las geometrías y no una segunda vista de deck.gl porque Streamlit controla el estado de la vista y solo admite una. Los límites usan `maxBounds` de deck.gl, que lleva la versión incluida en Streamlit 1.68; con el zoom inicial bajo, deck.gl encaja España en el ancho de cada pantalla. Las coordenadas reales no cambian en los datos: solo se mueven al dibujar |
| I25 | La tabla de los **mejores municipios cabe a lo ancho** sin desplazarse a la derecha: la provincia va entre paréntesis junto al municipio, las columnas tienen ancho fijo y estrecho, y en pantalla se quitan la puntuación 0-100 y los puntos fuerte y débil (las dos descargas en CSV siguen llevando todas las columnas). La tabla de comparación del **simulador de costes** muestra nombres legibles y traducidos (Clima, Energía, Días ≥ 35 °C, Habitantes a 50 km…) en lugar de los nombres internos (`nota_clima`, `dias_calor_35`…) | Lo pidió el usuario. La puntuación 0-100 repite la nota 1-10, y el punto fuerte y el débil son la nota más alta y la más baja de las que ya se ven en la fila; quitarlos era lo que hacía falta para caber en una pantalla de 1400 px con la barra lateral abierta. Las dos tablas comparten una sola función de configuración de columnas, así que los nombres coinciden |
| I26 | El proyecto se llama **Emplaza** (de *emplazar*: elegir dónde poner algo), con el eslogan «Elige con datos dónde vivirán tus datos». Logo: un pin de ubicación violeta con un rack de servidores dentro y luces rosas (colores Aurora del dashboard). Va en la portada del dashboard (encima del eslogan, que sustituye a «¿Dónde poner un centro de datos?»), como icono y título de la pestaña del navegador, y en el README y el índice de la documentación (versión clara u oscura según el tema de GitHub). Los archivos están en `src/cpd/recursos/` y `docs/figuras/` | Lo pidió el usuario. Se eligió Emplaza frente a Atalaya, Solar (se confunde con la fotovoltaica) y Nodo Ibérico (largo) porque dice lo que hace la plataforma y funciona en castellano, catalán (*emplaçar*) e inglés (*emplacement*). El icono de la pestaña va en PNG porque Streamlit no acepta SVG como `page_icon`; el logo de la portada va incrustado en `data:` para no depender de servir archivos estáticos |
| I27 | Repaso visual de toda la página (en 1280, 1400 y 1600 px y en los tres idiomas, con comprobaciones automáticas de texto cortado, solapado o desbordado): eslogan sin la «g» cortada; tooltip del mapa visible aunque salga del mapa; límites del mapa con margen para que el recuadro de Canarias no se corte sea cual sea la forma del mapa; leyenda de colores debajo del mapa (encima la tapaba el botón de pantalla completa); textos de las métricas que pasan a otra línea o se ajustan en lugar de cortarse con «…»; selectores de zona con texto propio («Toda España», «Todas las provincias») en lugar del «Choose options» de Streamlit; cabecera translúcida para que el texto no pase por debajo del menú y sin el botón «Deploy»; márgenes laterales más estrechos; ranking que cabe a lo ancho también a 1280 px (columnas de nota con el ancho de su título, nombre del municipio completo y nota con coma decimal); comparación del simulador traspuesta (municipios en columnas) y con alto para todas las filas | Lo pidió el usuario con capturas del tooltip cortado y la «g» del eslogan. Queda una cosa que no depende del código: al hacer clic en un municipio, Streamlit dibuja el resto al 40 % de opacidad para destacar el elegido; es un valor fijo del componente y no se puede cambiar desde Python |
| I28 | **Puestos sin empates**: cada municipio candidato tiene un puesto distinto. Se ordena por la puntuación 0-100 y, si dos municipios tienen la misma, por orden alfabético del nombre sin contar tildes ni mayúsculas (`viabilidad.ordenar_y_numerar`). Antes los empates compartían puesto (por ejemplo, seis municipios en el 52 y el siguiente en el 59) | Lo pidió el usuario: la tabla mostraba muchos municipios con el mismo puesto. Se desempata dentro de la misma puntuación 0-100 y no dentro de la misma nota 1-10 para no perder el orden que da la puntuación: si no, el primero de los que tienen un 8,5 sería el primero del alfabeto |
| I29 | El repositorio incluye las **tablas procesadas que lee el dashboard** (`data/processed/*.parquet`, el GeoJSON del mapa y un JSON de validación: unos 14 MB de datos públicos), para que el profesor lo abra tras clonar sin claves ni descargas. Se quedan fuera la carpeta `pendiente/` (230 MB de teselas intermedias del MDT), el almacén DuckDB (el dashboard funciona sin él leyendo los Parquet) y el JSON bruto de PeeringDB: lleva 47 correos y 34 teléfonos de contacto, así que el dashboard toma los mismos 69 CPD de `cpd_existentes.parquet` cuando el JSON no está. Comprobado clonando el repositorio en una carpeta vacía: el dashboard abre sin errores y pasan los tests. La prueba de velocidad del modelo de costes pasa a un límite de 2 s con la mejor de tres medidas: con 1 s y una sola medida fallaba en el clon limpio (1,5 s) sin que el código fuera más lento | El profesor tiene que poder revisar la web sin las claves del equipo. La única clave (`AEMET_API_KEY`) solo la usa la descarga, no el dashboard; lo que faltaba tras clonar eran los datos, que estaban fuera de git. Se rechazó subir los 2,2 GB de datos brutos y el almacén (no hacen falta para el dashboard) y subir el JSON de PeeringDB tal cual (datos de contacto de terceros) |
| I30 | Para fusionar el PR a `main` se descarta el commit `db30a51` de `main`, que actualizaba el **prototipo inicial**: se fusiona `main` con la estrategia `ours`, así que queda en el historial pero sus ficheros (datos y modelos del prototipo, `integrate_real_data.py`, `src/etl/municipal_dataset.py`) no vuelven | Ese prototipo lo sustituye la arquitectura actual (`src/cpd`), que ya integra los datos reales; mantenerlo junto a ella duplicaría código y datos. Su cambio en `.gitignore` ya lo cubre el actual. Se rechazó conservar sus ficheros junto a los nuevos |
| I31 | La documentación que se entrega es una **web MkDocs Material** (`mkdocs.yml`, carpeta `docs/`), que `.github/workflows/documentacion.yml` comprueba con `mkdocs build --strict` en cada PR y publica en GitHub Pages (rama `gh-pages`) en cada cambio en `main`; no el documento Word. Sección principal con la estructura **Planteamiento** (objetivo e hipótesis H1-H6), **Objetivos y tecnologías** (cómo se resuelve cada objetivo, con qué y por qué), **Experimentos** (qué se probó, resultados y qué se queda o se va) y **Conclusiones**, más **Manual de uso**, **Vídeo** (con los casos de prueba y el guion, a falta del vídeo) e **Informes**. Los informes 01-06, 09 y 10 siguen siendo la versión detallada y se enlazan desde las secciones nuevas; se corrigen sus estados superados (RF-16, RF-17 y RF-31, módulo sin responsable, clima pendiente, vistas del mapa, rango de puestos). Las traducciones `en/` y `ca/`, el Word y los manuales 07 y 08 quedan fuera de la web | Lo pidió el usuario: se entrega la página web. Revierte en parte el descarte de MkDocs de esta sección (entonces la entrega era el Word). Se reutilizan los informes en lugar de reescribirlos para no tener dos versiones de las mismas cifras. Hace falta activar una vez *Settings → Pages* en GitHub. Descartados: actualizar el Word (`generar_docx.py` no se toca) y traducir la web por ahora |
| I32 | **Enlaces tipo Wikipedia**: los términos de `scripts/web/terminos.yml` (unos 60: CPD, PUE, DuckDB, Holt-Winters, PR-AUC, REE…) se resaltan y enlazan la primera vez que aparecen en cada página a la página que los explica, con su definición al pasar el ratón. Lo hace un *hook* de MkDocs (`scripts/web/enlaces_wiki.py`) al compilar, que genera también el glosario desde el mismo fichero. No enlaza en títulos, código, enlaces existentes ni en la propia página de destino | Lo pidió el usuario. Hacerlo al compilar evita escribir a mano cientos de enlaces que se desfasarían, y `mkdocs build --strict` comprueba que cada destino y ancla existe. Descartados: las abreviaturas de Markdown (dan la definición pero no llevan a la página) y enlazar todas las apariciones (satura el texto) |
| I33 | **Manual de uso** nuevo en la web (`docs/manual/`): instalación, datos y modelos desde cero (clave de AEMET, descarga manual del SNCZI y pipeline en orden), uso del dashboard con 10 capturas, línea de comandos y Python, mantenimiento y despliegue, y problemas frecuentes. Sustituye en la web a los manuales 07 y 08. Las capturas salen de un clon limpio de `main` con `scripts/web/capturas_dashboard.py` (Playwright con el Edge o el Chrome del sistema, sin descargar navegadores) | Lo pidió el usuario: un manual que explique todo, desde descargar los datos hasta usar la página. Los manuales 07 y 08 tenían el pipeline en otro orden y textos superados (leyenda encima del mapa, rango de puestos, clima sin descargar). Con un script, las capturas se repiten cuando cambie el dashboard. Descartado: capturas a mano |
| I34 | **Diagramas y gráficos numerados**: 19 diagramas (Mermaid y un esquema) y 57 figuras con una leyenda «Figura N · título», un ancla propia y un párrafo que explica cómo leerlos, reunidos en un **índice de figuras** (`informes/figuras.md`). Los numera un segundo *hook* (`scripts/web/figuras.py`) a partir de un comentario `<!-- figura: id \| título -->` encima de cada una, en el orden del menú. Diez gráficos nuevos se calculan con los resultados reales de `models/` (`scripts/web/graficos_web.py`): pesos, aporte de cada dimensión en los 15 mejores, distribución de la nota, ROC-AUC frente a la población, versiones de la nota, error según la temperatura, tornado de sensibilidad, desglose de costes, efecto del clima y validación con origen móvil | Lo pidió el usuario: elementos gráficos con su explicación y bien indexados. Los comentarios no se ven en GitHub, así que los informes se leen igual allí. Los gráficos siguen la paleta categórica validada para daltonismo y un solo tono para las series únicas. Descartados: el diagrama entidad-relación de Mermaid (salía demasiado ancho para leerse; se cambió por dos estrellas) y el cronograma de Mermaid para la validación (texto ilegible; se cambió por un gráfico) |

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
