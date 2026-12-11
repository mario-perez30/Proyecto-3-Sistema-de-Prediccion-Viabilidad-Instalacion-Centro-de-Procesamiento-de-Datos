# Experimentos · Nota de viabilidad

La nota no tiene una «respuesta correcta» con la que entrenarse. Por eso cada versión se contrastó con lo único observable: **dónde ha construido ya CPD el mercado**. Salvo que se diga otra cosa, las cifras son las de la línea de comandos (`python -m cpd puntuar`): CPD de 50 MW, municipios de al menos 5.000 habitantes y 100.000 a 50 km, es decir, **1.293 candidatos**. Salen de `models/viabilidad/`.

## N1 y N2 · De la primera versión a los pesos actuales { #versiones }

**Pregunta.** ¿Ponen las dimensiones y los pesos arriba a los municipios que el mercado ya ha elegido? Medida: percentil mediano de los municipios con CPD de PeeringDB (100 = el mejor).

| Versión | Percentil mediano | En el 25 % superior | Qué pasaba |
|---|---|---|---|
| Primera | 24 | 0 % | Premiaba pueblos de montaña remotos: **Capileira**, en Sierra Nevada, salía 2.º |
| Segunda, sin transporte | 77,4 | 52,2 % | Cambios explicados abajo |
| Con transporte al 10 % | 80,3 | 55,1 % | Efecto de añadir solo el transporte |
| **Transporte al 15 % y pesos revisados** | **81,3** | **59,4 %** | Clima, energía y talento bajan 5 puntos cada uno |

<!-- figura: versiones-nota | Cómo mejoró la nota frente a los CPD reales en cada versión -->
![Percentil mediano de los CPD reales en cada versión de la nota](../figuras/web/g05_validacion_versiones.png)

Cada barra es una versión de la nota y su altura, el puesto mediano (en percentil, 100 = el mejor) de los municipios donde ya hay un CPD. El gran salto es de la primera a la segunda versión; la última barra (en violeta) es la nota actual, con conectividad y agua ([N3](#integracion)). Las cuatro primeras se cuentan por CPD con los 69 de PeeringDB, igual que la última, para poder compararlas.

Los cambios de la segunda versión tienen sentido por sí mismos, no solo porque mejoren el resultado:

- un **mínimo de 5.000 habitantes**: sin suelo industrial, servicios ni accesos no se construye un CPD grande;
- **más peso al talento**, que mide la cercanía a un área metropolitana (personal, clientes y fibra);
- el suelo valora una **densidad periurbana** (polígonos industriales), no «cuanto menos denso, mejor»;
- **menos peso a la energía**, que apenas distingue entre municipios peninsulares;
- la escala se calcula **solo entre los candidatos**.

!!! warning "No es una prueba independiente"
    Los pesos se eligieron comparando siete combinaciones sobre **los mismos 69 CPD** con los que se valida, así que estas cifras pueden ser optimistas. No se eligió la combinación con mejor percentil (84,1) porque dejaba la energía en solo un 5 %. La validación independiente es la de [N7](#validacion-nota).

**Veredicto.** <span class="se-va">Se va</span> la primera versión. <span class="con-cambios">Con cambios</span>: la segunda, con transporte al 15 %. Son los pesos del perfil «CPD grande» que se aprobaron en la revisión con el profesorado (Gate 2).

## N3 · Conectividad y agua dentro de la nota { #integracion }

**Pregunta.** Al integrar el trabajo de los dos miembros del equipo, ¿cómo se añaden las variables de conectividad, red eléctrica, relieve, sismicidad y agua sin rehacer los pesos aprobados?

**Qué se hizo.** Las variables nuevas entraron **como criterios dentro de las dimensiones existentes**, sin tocar los pesos entre dimensiones (decisión I02). La conectividad (20 %) y el agua (5 %) pasaron de «pendientes» a calculadas.

**Resultado.** El percentil mediano de los CPD reales, contado por CPD, pasó de **81,3 a 91,0**. La conectividad es la que más acerca la nota al mercado: los municipios del Llobregat, junto al punto neutro de Barcelona, suben a los primeros puestos.

| Puesto | Municipio | Provincia | Puntuación (0-100) |
|---|---|---|---|
| 1 | **Tres Cantos** | Madrid | 82,1 |
| 2 | Abrera | Barcelona | 79,2 |
| 3 | Sant Adrià de Besòs | Barcelona | 79,0 |
| 4 | El Prat de Llobregat | Barcelona | 78,7 |
| 5 | Sant Boi de Llobregat | Barcelona | 78,5 |
| 8 | Colmenar Viejo | Madrid | 77,9 |

<!-- figura: contribucion-top15 | Qué aporta cada dimensión a la puntuación de los 15 mejores municipios -->
![Aporte de cada dimensión en los 15 mejores municipios](../figuras/web/g02_contribucion_top15.png)

Cada barra es la puntuación de un municipio descompuesta en lo que aporta cada dimensión (su nota por su peso). Todos los primeros se parecen: mucho talento y conectividad. Lo que los separa es sobre todo el clima (Guadarrama, más fresco, aporta más en naranja) y el agua (Tres Cantos y Colmenar Viejo, en la cuenca del Tajo, aportan menos en violeta).

**Veredicto.** <span class="se-queda">Se queda</span>. <span class="se-va">Se va</span> la nota de 1 a 10 que había desarrollado Arnau por su cuenta (M1): tener dos notas confundiría al usuario, y sus variables se aprovechan dentro de esta.

## N4 · La nota de agua se saturaba { #agua }

**Problema.** La primera versión daba un **0 en agua a 415 de los 1.293 candidatos** (el 32 %), incluidos Madrid, Tres Cantos y Alcobendas. Había tres causas:

1. El índice de estrés de Aqueduct **se satura en 5** y empata a 1.783 municipios en el máximo.
2. La nota normaliza entre candidatos, así que el peor recibe 0, y **todos los empatados en el máximo sacaban 0**.
3. Había una sola señal: las alternativas de Aqueduct se correlacionan entre 0,96 y 0,99 con ella.

**Qué se probó.** Un **índice de estrés sin tope** calculado a partir del ratio extracciones/recurso, `1 + log2(ratio / 0,1)`, tres indicadores nuevos (sequía, variabilidad interanual y estacional) y una **escala absoluta** (mejor y peor valor fijos) para las variables con significado físico.

| Municipio | Nota de agua antes | Después |
|---|---|---|
| Madrid | 0 | 34,2 |
| Tres Cantos | 0 | 34,2 |
| Murcia (extrae el 756 % de su recurso) | — | 26,9 |
| Zaragoza | — | 63,9 |
| Lugo | — | 67,3 |

**Resultado.** La nota de agua de los candidatos va de 19,3 a 82,5 y **ya no hay ningún 0**.

**Veredicto.** <span class="se-queda">Se queda</span>. Limitación que sigue abierta: Aqueduct mide la subcuenca del municipio, y las grandes ciudades se abastecen de embalses de otras subcuencas, así que el riesgo de Madrid o Barcelona está exagerado. El peso del 5 % limita el efecto.

## N5 · La potencia del CPD no cambiaba la nota { #potencia }

**Problema.** Con la escala relativa, multiplicar el consumo del CPD por una constante no cambiaba ninguna nota: el ranking era **idéntico con 5, 50 y 300 MW**.

**Qué se hizo.** El peso del CPD sobre la demanda de su comunidad pasó a una **escala absoluta**: nota 100 con un 0 % y nota 0 con un 25 % o más (decisión I09).

**Resultado.** La potencia ya influye, aunque poco, porque la variable pesa el 2,4 % del total: de 50 a 300 MW, −1,0 puntos de media y −2 como máximo; el top 10 no cambia.

**Veredicto.** <span class="se-queda">Se queda</span>. <span class="se-va">Se van</span> la escala logarítmica y subir el peso de la variable, porque no había forma de validarlos.

## N6 · ¿Cuánto depende el ranking de los pesos? { #estabilidad }

**Pregunta.** Los pesos son una elección, no una verdad. ¿Cuánto se mueve el ranking si cambian?

**Qué se hizo.** Se sortearon **500 combinaciones de pesos** alrededor de los oficiales (distribución de Dirichlet de concentración 40: un peso del 20 % varía unos ±6 puntos) y se recalculó el puesto de cada candidato (`src/cpd/estabilidad.py`).

**Resultado.**

- **8 de los 10 primeros** siguen en el top 10 en más de la mitad de las combinaciones.
- **Tres Cantos** es el más robusto: top 10 en el 99 % de los casos.
- El rango de puestos (percentiles 5 a 95) de los 50 primeros es de 42 puestos de mediana: **el top 50 es un grupo de buenos candidatos, no un orden fijo**.

**Veredicto.** <span class="se-queda">Se queda</span> como análisis. La lectura prudente es citar **zonas** (norte de Madrid, Llobregat) y no un único «mejor municipio». Desde que los pesos son fijos en el dashboard (D3), el cálculo ya no se hace allí y sigue en la memoria.

## N7 · ¿Supera la nota a una referencia trivial? { #validacion-nota }

**Pregunta** (hipótesis H2). Si la nota tiene sentido, los municipios con CPD deberían puntuar más alto. Pero ¿lo hace mejor que ordenar los municipios **solo por su población**?

**Qué se hizo.** Se mide el **ROC-AUC** de la nota: la probabilidad de que un municipio con CPD puntúe más que uno sin él (0,5 = azar). Se cuenta cada municipio una vez, con un intervalo del 95 % por bootstrap (1.000 réplicas), en tres conjuntos de CPD (`src/cpd/fiabilidad.py`):

| Conjunto de CPD | Municipios | AUC de la nota | AUC solo con la población |
|---|---|---|---|
| **Grandes operadores** (Equinix, Digital Realty, Data4, Microsoft, Amazon…) | 15 | **0,90** [0,81-0,96] | 0,89 [0,81-0,96] |
| Todos (PeeringDB y OpenStreetMap) | 49 | 0,70 [0,63-0,78] | 0,88 [0,81-0,93] |
| Solo OpenStreetMap, **no usados para ajustar los pesos** | 16 | 0,60 [0,45-0,73] | 0,78 [0,63-0,89] |

<!-- figura: auc-nota-poblacion | La nota frente a la población para separar los municipios con CPD -->
![ROC-AUC de la nota y de la población con su intervalo](../figuras/web/g04_auc_nota_poblacion.png)

Cada punto es un ROC-AUC y la línea, su intervalo del 95 %; a la derecha es mejor y la línea discontinua es el azar. En los grandes operadores, la nota (azul) y la población (naranja) casi se tocan. En la muestra no usada para ajustar, el intervalo de la nota cruza el azar.

**Resultado.**

- La nota separa muy bien los CPD de los **grandes operadores**, los comparables a un CPD grande, pero **igual que la población, no mejor**.
- En la muestra que **no se usó para ajustar** los pesos, la nota no se distingue del azar: muchos de esos CPD son de gobiernos y bancos, que se instalan donde está la organización.
- Entre municipios de tamaño parecido la nota sigue separando (AUC de 0,65 a 0,69), y en una regresión logística aporta información más allá de la población (p = 0,007). **La nota no es solo «ciudad grande»**, pero tampoco predice mejor que ella dónde está hoy el mercado.

**Veredicto.** <span class="se-queda">Se queda</span> como validación honesta, y la muestra no vista **no se usa para reajustar los pesos**: es la única independiente.

## N8 · Nota de 1 a 10 en medios puntos { #nota-1-10 }

**Problema.** Entre el puesto 10 y el 50 hay solo 3,8 puntos sobre 100: mostrar un decimal aparentaba una precisión que no hay. El enunciado pide además una nota de 1 a 10.

| Alternativa | Resultado |
|---|---|
| **1 + 9 × puntuación / 100, redondeada a medios puntos** | Muestra la precisión real; la puntuación 0-100 sigue en los cálculos y en el CSV |
| Reescalar por percentiles | La nota dependería aún más de los demás candidatos |
| Redondear a enteros | Los diez primeros quedarían casi todos empatados en 8 |

**Veredicto.** <span class="se-queda">Se queda</span> la nota en medios puntos (decisión I11).

## N9 · Variables de contexto fuera de la nota { #contexto }

**Pregunta.** Se añadieron variables que pedía el enunciado: humedad, viento, envejecimiento, paro, renta y zona inundable. ¿Deben entrar en la nota?

**Resultado.** No. Los pesos se aprobaron en el Gate 2 y cambiarlos a días de la defensa movería todo el ranking sin una validación que lo respalde. Además, en el clasificador de validación empeoraban el resultado ([V5](validacion.md#contexto)).

**Veredicto.** <span class="se-va">Se va</span> de la nota. <span class="se-queda">Se queda</span> como **contexto** en la ficha del municipio, para valorar el sitio.

## Robustez interna { #robustez }

| Prueba | Resultado |
|---|---|
| Normalización por mínimo y máximo frente a rangos percentiles | Correlación de Spearman de 0,98; 41 de los 50 primeros coinciden |
| Variables sin dato con nota neutra de 50 frente a 0 o 100 | 55 candidatos afectados, ninguno del top 50; cambio máximo de 6,3 puntos |
| Compensación entre dimensiones | Ningún municipio del top 50 tiene una dimensión por debajo de 25 |

Más detalle en el [informe de análisis](../04_analisis_datos.md#415-fiabilidad-de-la-nota-municipal).
