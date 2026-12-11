# Experimentos · Costes CAPEX y OPEX

Las cifras salen de `models/costes/resumen.json` (`python -m cpd costes`), con los tres CPD de ejemplo en los 8.132 municipios:

| Tamaño | Potencia TI | Tier | Refrigeración | Uso |
|---|---|---|---|---|
| edge | 1 MW | II | aire | 60 % |
| empresa | 10 MW | III | aire | 70 % |
| hyperscale | 100 MW | III | evaporativa | 80 % |

## C1 · ¿Aprendizaje automático o fórmulas? { #enfoque }

**Pregunta.** ¿Cómo se estima el coste de un CPD que no existe en cada municipio?

| Alternativa | Veredicto | Motivo |
|---|---|---|
| Aprendizaje automático supervisado | <span class="se-va">Se va</span> | No hay datos públicos de costes reales de CPD. Con unos pocos proyectos anunciados, sin desglose ni año común, el modelo aprendería ruido |
| Un coste fijo por MW | <span class="se-va">Se va</span> | Daría el mismo precio en todos los municipios. Se conserva como base del CAPEX |
| **Modelo paramétrico *bottom-up*** | <span class="se-queda">Se queda</span> | Cada partida es una fórmula con la potencia, la refrigeración y los indicadores del municipio: explica **por qué** un municipio cuesta más |

## C2 y C3 · Un intervalo creíble { #intervalo }

**Problema.** La primera versión daba el rango bajo-alto multiplicando el coste por 0,85 y 1,20 y usando a la vez el precio eléctrico más bajo y el más alto. Eso combina **todos los extremos a la vez**, un caso que casi nunca ocurre.

**Qué se hizo.** Una **simulación de Monte Carlo** de 200 repeticiones (semilla 42, reproducible). En cada una:

<!-- diagrama: monte-carlo | Cómo se obtiene el intervalo de los costes con Monte Carlo -->
```mermaid
flowchart LR
    A[Supuestos inciertos<br/>coste por MW, red,<br/>mantenimiento, peajes…] -->|factor triangular<br/>bajo-central-alto| C
    B[Precio eléctrico<br/>previsto con su banda] -->|un desplazamiento<br/>por simulación| C
    C[Calcular CAPEX y OPEX<br/>del municipio] --> D[200 resultados]
    D --> E[Percentil 5: bajo<br/>Mediana: central<br/>Percentil 95: alto]
```

Cada repetición sortea a la vez todos los supuestos y una trayectoria del precio, y calcula los costes. Con las 200 se ordenan los resultados y se toman los percentiles 5 y 95 como intervalo del 90 %.

- cada supuesto incierto se multiplica por un factor sorteado con una distribución **triangular** entre un valor bajo y uno alto;
- la trayectoria del precio eléctrico se desplaza hacia las bandas del 90 % de la previsión, con un único número aleatorio por simulación, de modo que un año caro tiende a venir con otros años caros.

| Supuesto | Factor bajo – alto | Origen |
|---|---|---|
| Coste por MW | ×0,80 – ×1,30 | Turner & Townsend: los mercados europeos van de unos 8 a 13 US$/W |
| Conexión a la red | ×0,70 – ×1,50 | Costes unitarios de red según el trazado |
| Mantenimiento | ×0,75 – ×2,00 | Del 1,5 % al 4 % del CAPEX de edificio |
| Peajes y cargos | ×0,67 – ×1,40 | De 12 a 25 €/MWh según la tarifa |
| Personal | ×0,60 – ×1,50 | De 0,6 a 1,5 personas por MW |

**Resultado.** El intervalo son los **percentiles 5 y 95** de las simulaciones:

| Tamaño | CAPEX, mediana de los municipios (P5 – P95) | OPEX del año 1 |
|---|---|---|
| edge (1 MW) | 9,0 M€ (8,1 – 10,7) | 1,2 M€ |
| empresa (10 MW) | 108,6 M€ (97,8 – 129,1) | 13,6 M€ |
| hyperscale (100 MW) | 963,0 M€ (850,6 – 1.148,5) | 131,4 M€ |

<!-- figura: desglose-costes | En qué se va el dinero de un hyperscale de 100 MW -->
![Desglose del CAPEX y del OPEX del hyperscale](../figuras/web/g08_desglose_costes.png)

A la izquierda, el CAPEX por partidas; a la derecha, el OPEX del primer año (medianas de los 8.132 municipios). El edificio se lleva el 97 % de la inversión y la energía, tres cuartas partes del gasto anual; los equipos TI y la fotovoltaica salen a 0 porque en este tamaño de ejemplo no se piden.

**Veredicto.** <span class="se-va">Se va</span> la combinación de extremos. <span class="se-queda">Se queda</span> Monte Carlo: es la misma idea que las bandas de error de la previsión eléctrica, aplicada a un modelo sin una serie histórica con la que medir el error.

## C4 · Calibrar el coste por MW { #calibracion }

**Pregunta.** El coste de construir por MW se había fijado en 8,0 M€/MW como orden de magnitud. ¿Hay una referencia publicada?

**Resultado.** El *Data Centre Construction Cost Index 2025* de Turner & Townsend da **10,0 US$/W en Madrid**, unos **8,9 M€/MW**. Con ese valor, el CAPEX central de un hyperscale de 100 MW (mediana de 963 M€, mínimo de 900 M€) cae dentro del rango de 600 a 1.200 M€ que se cita para los proyectos anunciados en España; el máximo (1.242 M€, en Frigiliana) lo supera ligeramente. `python -m cpd costes` hace esta comprobación en cada ejecución y da un error si no se cumple.

**Veredicto.** <span class="con-cambios">Con cambios</span>: de 8,0 a 8,9 M€/MW. Es el único supuesto con una referencia externa; el resto son órdenes de magnitud.

## C5 · ¿Qué supuesto pesa más? { #sensibilidad }

**Pregunta** (hipótesis H4). ¿Es el precio de la electricidad la mayor fuente de incertidumbre, más que el coste de construir?

**Qué se hizo.** Un **análisis de sensibilidad**: cada supuesto se lleva a su extremo bajo y alto, uno a uno, y se mide cuánto oscila el coste total en la vida útil. Hyperscale, coste central de 2.516,9 M€:

| Supuesto | Oscilación del coste de la vida útil |
|---|---|
| **Precio eléctrico** | **1.756 M€** |
| Coste por MW | 670 M€ |
| Mantenimiento | 346 M€ |
| Peajes y cargos | 174 M€ |
| Otros (seguros, impuestos) | 144 M€ |
| Personal | 49 M€ |

<!-- figura: tornado-sensibilidad | Análisis de sensibilidad del coste de la vida útil (gráfico de tornado) -->
![Gráfico de tornado de la sensibilidad](../figuras/web/g07_tornado_sensibilidad.png)

Es un gráfico de **tornado**: cada barra muestra cuánto se mueve el coste total en la vida útil si ese supuesto pasa a su valor bajo (azul) o alto (naranja), con los demás quietos. La línea vertical es el valor central. Cuanto más ancha la barra, más importa el supuesto; el precio eléctrico domina con diferencia.

<!-- figura: coste-energia-escenarios | Coste anual de la energía de un CPD de 50 MW con el precio previsto -->
![Coste anual de la energía del CPD](../figuras/09_coste_cpd_ejemplo.png)

Para un CPD de 50 MW (PUE 1,3 y carga del 75 %), cada barra es el coste central de la energía del año y la línea, el rango entre el precio optimista y el pesimista: de unos 10 a 65 M€ al año desde 2030. Ningún otro supuesto del modelo mueve tanto la factura.

**Resultado.** El precio eléctrico pesa **2,6 veces más** que el coste de construir, y el orden es el mismo en los tres tamaños. La energía es además la partida dominante del OPEX: 97,2 de los 131,4 M€ del primer año en un hyperscale.

**Veredicto.** <span class="se-queda">Se queda</span>. Consecuencia práctica: la previsión del precio (y sus bandas) importa más que afinar los supuestos de construcción, y un contrato de compra a largo plazo (PPA) es la mejor protección.

**Escenario de crisis.** Si se repiten durante dos años los precios de 2022 (167,5 €/MWh de media), el OPEX del primer año sube **entre un 48 % y un 50 %**; el CAPEX no cambia.

## C6 · ¿Cuánto influye el clima? { #clima }

**Pregunta** (hipótesis H6). El enunciado afirma que un clima más frío reduce mucho los costes de refrigeración. ¿Cuánto, con los datos?

**Qué se hizo.** El PUE real de cada municipio se corrige con sus **grados-día de refrigeración**. La equivalencia se ajustó con los 8.132 municipios: 77 °C·día por cada grado de temperatura media (correlación de 0,88) y 334 °C·día a 15 °C, la temperatura de referencia del PUE base.

**Resultado.** Para el CPD de empresa (10 MW, aire), el PUE real va de **1,44 en el municipio más fresco a 1,64 en el más cálido**, y la factura eléctrica anual de **9,8 a 11,2 M€: un 14 % más**.

<!-- figura: clima-energia | Factura eléctrica del mismo CPD en cada municipio -->
![Coste de la energía del año 1 en los 8.132 municipios](../figuras/web/g09_clima_energia.png)

Es el mismo CPD de 10 MW con aire en los 8.132 municipios: solo cambia el clima. Las barras cuentan cuántos municipios tienen cada factura. Del más fresco al más cálido hay 1,4 M€ al año de diferencia; la mayoría se agrupa en la parte baja porque el clima de buena parte de España es templado.

**Veredicto.** <span class="se-queda">Se queda</span>. El clima importa y por eso pesa un 20 % en la nota, pero bastante menos que el precio de la electricidad (C5).

## Limitaciones que siguen abiertas { #limitaciones }

- Salvo el coste por MW, los supuestos son órdenes de magnitud: el intervalo es tan bueno como sus factores.
- No hay una validación con costes reales de CPD: no existe una serie pública con la que medir el error.
- Sin economías de escala: el coste por MW es el mismo para 1 que para 100 MW.
- El agua tiene un único precio nacional, así que el estrés hídrico se ve en los avisos y en la nota, no en el OPEX.
- El **ROI** usa por defecto un ingreso todo incluido de 220 €/kW/mes (alquiler de unos 130 €/kW/mes más la energía repercutida). Con 140 €/kW/mes, el alquiler sin energía, el CPD no se recuperaría nunca. El usuario lo cambia en la barra lateral.

Más detalle en el [informe de análisis](../04_analisis_datos.md#412-modelo-de-costes-m2-capex-y-opex-por-municipio).
