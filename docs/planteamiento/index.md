# Planteamiento

## El problema { #problema }

La nube y la inteligencia artificial están multiplicando la construcción de **centros de procesamiento de datos (CPD)**. Elegir dónde construir uno es una decisión estratégica que se paga durante 15 o 20 años:

- un CPD grande consume tanta electricidad como una ciudad mediana y necesita una subestación de alta tensión cerca;
- necesita agua para refrigerarse, o energía extra si se refrigera con aire en un clima cálido;
- necesita fibra y un punto neutro de Internet cerca para que la latencia sea baja;
- y necesita suelo llano, personal técnico, accesos por carretera y poco riesgo sísmico o de inundación.

Esa información existe, pero está repartida en decenas de fuentes públicas con formatos, escalas y fechas distintas: REE publica la demanda eléctrica por comunidad, AEMET el clima por estación, el INE la población por municipio, SETID la cobertura de fibra, OpenStreetMap las subestaciones y las autovías… Nadie la ha juntado por municipio pensando en un CPD.

## Objetivo { #objetivo }

> Desarrollar una plataforma Big Data que analice y prediga la viabilidad de instalar un CPD en **cualquier municipio español** a partir de variables técnicas, energéticas, medioambientales, demográficas, económicas y de infraestructuras, con una **puntuación global de viabilidad** y **previsiones a corto y medio plazo** sobre su sostenibilidad operativa.
>
> — Enunciado del Proyecto 3

Traducido a lo que entrega Emplaza:

| El usuario da… | …y obtiene |
|---|---|
| Las características del CPD: potencia TI, PUE, refrigeración, Tier, requisitos de renovables, latencia y agua, compra o alquiler del suelo, vida útil | Una **nota de 1 a 10** para cada uno de los 8.132 municipios, con el desglose por dimensión, su punto fuerte y su punto débil |
| Una zona de búsqueda (opcional) | El **ranking** de los mejores municipios de esa zona |
| Un municipio concreto | Su **CAPEX y OPEX** con intervalo, el retorno de la inversión, la energía, el agua y la plantilla que necesitará y su peso sobre la red eléctrica |
| — | La **previsión a 10 años** de la demanda, la punta y el precio de la electricidad, con intervalos de confianza |

Los diez objetivos específicos del enunciado y cómo se ha resuelto cada uno están en [Objetivos y tecnologías](../objetivos/index.md).

## Hipótesis { #hipotesis }

El proyecto parte de seis hipótesis. Cada una se contrasta con un experimento, y la respuesta está en las [conclusiones](../conclusiones.md#hipotesis).

| Id | Hipótesis | Cómo se contrasta |
|---|---|---|
| H1 | Con **datos públicos y abiertos** se puede describir cada municipio en todo lo que importa a un CPD, sin datos de pago ni encuestas | Inventario de fuentes y variables frente a la lista del enunciado ([preguntas y variables](preguntas.md)) |
| H2 | Una **nota multicriterio** con esas variables pone arriba los municipios donde el mercado ya ha construido CPD | Validación de la nota con los CPD reales de PeeringDB y OpenStreetMap ([experimento](../experimentos/puntuacion.md#validacion-nota)) |
| H3 | La **demanda eléctrica** es predecible a corto plazo y la **temperatura** mejora la previsión | Backtesting con origen móvil frente a modelos ingenuos ([experimento](../experimentos/prevision.md#temperatura)) |
| H4 | El **precio de la electricidad** es la mayor fuente de incertidumbre del coste de un CPD, más que el coste de construirlo | Análisis de sensibilidad del modelo de costes ([experimento](../experimentos/costes.md#sensibilidad)) |
| H5 | Un modelo de **aprendizaje automático** con los indicadores territoriales distingue los municipios que tienen CPD, incluso en comunidades que no ha visto | Clasificadores con validación cruzada espacial ([experimento](../experimentos/validacion.md)) |
| H6 | Un **clima más frío** abarata la operación de un CPD (lo afirma el enunciado) | Efecto de los grados-día de refrigeración sobre el PUE y el OPEX ([experimento](../experimentos/costes.md#clima)) |

<!-- diagrama: hipotesis-experimentos | De cada hipótesis a su experimento y su resultado -->
```mermaid
flowchart LR
    H1[H1 · Datos públicos suficientes] --> E1[Inventario de fuentes<br/>frente al enunciado] --> R1[✅ Con huecos conocidos]
    H2[H2 · La nota coincide<br/>con el mercado] --> E2[ROC-AUC frente a la<br/>población, N7] --> R2[🔶 En parte]
    H3[H3 · Demanda predecible<br/>y la temperatura ayuda] --> E3[Backtesting de origen<br/>móvil, P1] --> R3[✅ Se cumple]
    H4[H4 · El precio es la mayor<br/>incertidumbre del coste] --> E4[Análisis de<br/>sensibilidad, C5] --> R4[✅ Se cumple]
    H5[H5 · El ML distingue dónde<br/>hay CPD] --> E5[Validación cruzada<br/>espacial, V1-V4] --> R5[✅ Aprende el mercado]
    H6[H6 · El clima frío<br/>abarata] --> E6[PUE y OPEX por<br/>municipio, C6] --> R6[✅ Con matices]
```

El diagrama resume el recorrido de cada hipótesis: a la izquierda lo que se suponía, en el centro el experimento que la pone a prueba y a la derecha el resultado, que se explica en las [conclusiones](../conclusiones.md#hipotesis).

## Alcance { #alcance }

**Dentro:**

- Los 8.132 municipios del INE, también Baleares, Canarias, Ceuta y Melilla.
- Un CPD nuevo de cualquier tamaño (de 1 MW de *edge* a cientos de MW de *hyperscale*), aunque los pesos de la nota están pensados para un **CPD grande**, como pide el enunciado.
- Previsiones nacionales de electricidad a 90 días y a 10 años.

**Fuera, con su motivo:**

| Fuera del alcance | Motivo |
|---|---|
| Capacidad de acceso a la red en cada nudo eléctrico | REE no la publica en un formato descargable por nudo; se usa la distancia a la subestación de 220 y 400 kV |
| Precio del suelo industrial por municipio | No hay fuente abierta; se usa el precio del suelo urbano de la provincia con un factor |
| Parcelas concretas y calificación urbanística | Requiere el catastro parcela a parcela y el planeamiento de cada ayuntamiento |
| Tráfico de red, operadores por municipio y cobertura 5G | La CNMC solo publica el desglose por operador a nivel provincial ([origen de datos](../02_origen_datos.md)) |
| Un presupuesto real del CPD | El modelo de costes da órdenes de magnitud para comparar municipios, no una oferta |

## Método de trabajo { #metodo }

Se siguió la guía *Cómo abordar un proyecto en IA* de la asignatura: definir el objetivo y las condiciones iniciales y finales, reunir los datos, analizarlos, modelar, validar contra referencias y presentar el resultado a un usuario que no es técnico.

<!-- diagrama: metodo | Método de trabajo: de las fuentes públicas al dashboard -->
```mermaid
flowchart LR
    A[Fuentes públicas] -->|ETL| B[(Data Lake<br/>raw y processed)]
    B -->|carga| C[(Data Warehouse<br/>DuckDB)]
    C --> D[Análisis exploratorio]
    C --> E[Previsión eléctrica]
    C --> F[Nota de viabilidad]
    C --> G[Costes CAPEX y OPEX]
    C --> H[Validación con CPD reales]
    E --> G
    F --> I[Dashboard Emplaza]
    G --> I
    H --> I
    E --> I
```

El diagrama se lee de izquierda a derecha. Las fuentes se descargan y limpian (ETL) en el *Data Lake*, se cargan en el almacén y de él beben los cinco bloques de análisis y modelado. Todos desembocan en el dashboard; la previsión del precio alimenta además el modelo de costes.

Dos reglas guiaron todo el trabajo:

1. **Ningún modelo se acepta sin compararlo con una referencia.** Las previsiones se comparan con modelos ingenuos y con la previsión oficial de REE; la nota, con los CPD que ya existen; el clasificador, con un modelo que no sabe nada; el coste, con un índice de construcción publicado.
2. **Cada decisión queda registrada con su motivo**, también las rechazadas, en la [bitácora](../09_gestion_proyecto.md#decisiones-de-la-integracion).
