# Objetivos 5 y 6 · Análisis exploratorio y correlaciones

## 5 · Análisis exploratorio { #eda }

El análisis tiene dos partes, porque el proyecto mezcla una serie temporal nacional (la electricidad) con un corte transversal de 8.132 municipios (el territorio). Las figuras se regeneran con `python scripts/informe_analisis.py`.

### La electricidad { #electricidad }

| Hallazgo | Por qué importa para un CPD |
|---|---|
| La demanda nacional es **casi plana desde 2011** (unos 711 GWh al día) y repunta un 2,9 % en 2025 | El crecimiento vendrá de consumos nuevos, como los CPD y el coche eléctrico, no de la tendencia |
| Doble estacionalidad: máximos en invierno y en verano; el fin de semana se consume un 13 % menos | El modelo necesita calendario, festivos y puentes |
| La demanda tiene **forma de U frente a la temperatura**: mínima hacia 18 °C y un 24 % más a 28 °C | La temperatura es la variable externa que más ayuda a prever |
| La **punta de verano ya supera a la de invierno**: récord de 45.772 MW el 23-07-2026 a las 14 h | Un CPD refrigera más justo en las horas punta de verano |
| El precio tuvo tres épocas: estable (2014-2020), crisis del gas (2021-2023, máximo de 545 €/MWh) y volátil desde 2024 | El precio es el mayor riesgo económico del CPD |
| El **perfil horario del precio se ha invertido** por la solar: unos 25 €/MWh a mediodía y más de 140 €/MWh a las 20-21 h | La fotovoltaica propia cubre justo las horas baratas; el riesgo está en la noche |

<!-- figura: an-demanda | Demanda eléctrica nacional diaria desde 2011 -->
![Demanda eléctrica nacional diaria](../figuras/01_demanda_diaria.png)

En gris, la demanda de cada día; en azul, su media móvil de 365 días. La serie es casi plana desde 2011, con el hundimiento del confinamiento de 2020 sombreado y el mínimo del apagón del 28-04-2025.

<!-- figura: an-perfil-horario | Perfil horario del precio por año -->
![Perfil horario del precio](../figuras/04_perfil_horario_precio.png)

Cada línea es un año: el precio medio de cada hora del día. En 2018 la curva era casi plana; en 2026 se hunde a mediodía por la producción solar y se dispara a las 20-21 h. Para un CPD, que consume igual a todas horas, la fotovoltaica propia cubre justo las horas más baratas.

<!-- figura: an-punta | Curva diaria de la demanda y punta por estación -->
![Curva diaria y punta por estación](../figuras/11_punta_perfil_y_estaciones.png)

A la izquierda, la demanda hora a hora de un día laborable medio de 2026 en invierno, verano y primavera; a la derecha, la punta máxima de invierno y de verano de cada año. La punta de verano, a las 14 h, ya supera a la de invierno, a las 20 h: el CPD refrigera más justo cuando la red está más cargada.

### El territorio { #territorio }

| Hallazgo | Consecuencia |
|---|---|
| El 85 % de los municipios tiene cobertura de 1 Gbps en más de la mitad de los hogares, pero solo 683 están a menos de 50 km de un **punto neutro** | La conectividad la decide la distancia al punto neutro, no la fibra |
| Canarias está a más de 1.000 km de la infraestructura peninsular | Las distancias se puntúan en escala logarítmica y recortadas a los percentiles 2 y 98, para que las islas no aplasten al resto |
| 3.358 municipios están en la categoría más alta de **estrés hídrico** | El agua penaliza sobre todo al centro y al sureste peninsular |
| La sismicidad vale 0 en 5.524 municipios | Distingue sobre todo entre «listado en la norma» y «no listado» |
| Las variables por comunidad (renovables, salario, estudios) solo tienen 19 valores | Identifican la región más que el municipio: se usan con un peso moderado |

El detalle, con todas las figuras y tablas, está en el [informe de análisis de los datos](../04_analisis_datos.md).

## 6 · Correlaciones con la viabilidad { #correlaciones }

La viabilidad no es una variable medida: no hay una lista de «municipios buenos para un CPD». Por eso se buscaron las correlaciones de tres formas:

1. **Entre indicadores** (Spearman, 7.975 municipios peninsulares). Ningún par de dimensiones distintas pasa de |ρ| = 0,41, así que **las dimensiones no se duplican entre sí**. Las redundancias fuertes están dentro de cada dimensión (fibra FTTH y de 1 Gbps; estrés hídrico actual y en 2050) y allí se reparte el peso.
2. **Con los municipios que ya tienen un CPD**. Por dimensión, las que mejor separan esos municipios son el transporte (ROC-AUC de 0,93), el suelo (0,89), el talento (0,84) y la conectividad (0,80). El **clima (0,36) y el agua (0,45) van al revés**: los CPD actuales están en Madrid y Barcelona, más cálidas y con más estrés hídrico que el norte.
3. **Con un modelo de aprendizaje automático y SHAP**. Las variables que más pesan para predecir dónde hay un CPD son la población, el suelo industrial, la densidad y la distancia al aeropuerto y a la autovía: las de **tamaño urbano**.

| Par de indicadores | ρ de Spearman |
|---|---|
| Distancia a subestación de 220 kV – distancia a salida de autovía | 0,41 |
| Cobertura de 1 Gbps – población | 0,40 |
| Población – distancia a salida de autovía | −0,38 |
| Grados-día de refrigeración – población | 0,36 |
| Grados-día de refrigeración – estrés hídrico | 0,32 |

!!! note "Idoneidad del sitio frente a ubicación del mercado"
    Que el clima y el agua «vayan al revés» no es un error de la nota. La nota mide lo que conviene a un CPD **nuevo** (refrigeración y agua más baratas); el mercado actual se ha instalado **cerca de los clientes**. Esta diferencia explica buena parte de los [experimentos de validación](../experimentos/validacion.md) y se retoma en las [conclusiones](../conclusiones.md).

<!-- figura: an-shap | Variables que más pesan para predecir dónde hay un CPD (SHAP) -->
![SHAP del clasificador de validación](../figuras/13_validacion_shap.png)

Cada fila es una variable, ordenada por su importancia, y cada punto un municipio: a la derecha empuja hacia «hay CPD» y a la izquierda hacia «no hay»; el color es el valor de la variable (rosa, alto; azul, bajo). Arriba aparecen las variables de tamaño urbano: población, suelo industrial y densidad.
