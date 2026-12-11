# Experimentos · Dashboard

El dashboard se fue cambiando a partir de pruebas con el propio usuario y de una revisión frente al enunciado. Cada cambio está en la [bitácora](../09_gestion_proyecto.md#decisiones-de-la-integracion) con su número de decisión (I12-I29).

## D1 · Tecnología del mapa { #mapa }

**Pregunta.** ¿Cómo se dibujan 8.132 polígonos municipales de forma fluida y se sabe en cuál hace clic el usuario?

| Alternativa | Veredicto | Motivo |
|---|---|---|
| **pydeck** (deck.gl, WebGL) | <span class="se-queda">Se queda</span> | Dibuja todos los polígonos con la tarjeta gráfica y Streamlit devuelve el municipio seleccionado |

Para que cargue en pocos segundos, los contornos se **simplifican a 300 m** sin dejar huecos entre vecinos (unos 6 MB) y se guardan en caché por combinación de colores.

**Canarias.** Al principio había un selector de vista (Península y Baleares, Canarias o España completa) y se podía alejar hasta ver el mundo. Se cambió por **Canarias en un recuadro** abajo a la izquierda, como en los mapas del INE, con zoom mínimo y límites (decisión I24). <span class="con-cambios">Con cambios</span>.

<!-- figura: ex-mapa-cpd | El mapa con Canarias en el recuadro y los CPD reales en rosa -->
![Mapa con los CPD reales](../capturas/04-mapa-cpd-reales.jpg){ .captura }

Una sola vista de España: Canarias va en el recuadro de abajo a la izquierda y el mapa no deja alejarse más allá. Los puntos rosa son los CPD de PeeringDB, que se concentran donde el mapa está más verde.

## D2 · Rediseño: ¿Streamlit o una web aparte? { #web-aparte }

**Pregunta.** La primera versión tenía pestañas y el estilo por defecto de Streamlit. El usuario quería una web actual, moderna y dinámica. ¿Cómo?

| Alternativa | Veredicto | Motivo |
|---|---|---|
| Una web aparte con una API | <span class="se-va">Se va</span> | De 5 a 7 días de trabajo y sustituía el dashboard entero, a pocos días de la defensa |
| JavaScript que modifique la página de Streamlit | <span class="se-va">Se va</span> | Frágil: se rompe con cada versión de Streamlit |
| Escalas de color «Aurora» y «Atardecer» para el mapa | <span class="se-va">Se va</span> | El semáforo rojo-amarillo-verde se entiende sin leyenda |
| **Streamlit con estilo «Aurora» en CSS**, una sola página y secciones numeradas | <span class="se-queda">Se queda</span> | Se consigue el aspecto sin cambiar de tecnología (decisión I12) |

## D3 · Pesos editables en el dashboard { #pesos }

**Qué se probó.** La barra lateral tenía deslizadores para cambiar el peso de cada dimensión, con el rango de puestos «si cambian los pesos» en la tabla.

**Resultado.** Había 23 controles abiertos a la vez y había que bajar mucho para llegar a los pesos (decisión I13). Además, con pesos distintos la nota dejaba de ser la validada con los CPD reales.

**Veredicto.** <span class="se-va">Se va</span> (decisión I22): la nota usa siempre los pesos aprobados en el Gate 2, igual para todos los usuarios, y el análisis de estabilidad queda en la memoria ([N6](puntuacion.md#estabilidad)). La barra lateral deja a la vista lo esencial (tamaño, potencia y zona) y el resto en bloques plegados.

## D4 · Requisitos del CPD como filtros { #requisitos }

**Pregunta.** El enunciado pide configurar el CPD con sus requisitos (renovables, latencia, agua). ¿Son pesos de la nota o filtros?

**Resultado.** Son **filtros** (decisión I20): son condiciones de sí o no del cliente y no se compensan con otra dimensión.

- **Renovable mínima** de la comunidad (%).
- **Latencia máxima** al punto neutro más cercano: distancia en línea recta × 1,5 de recorrido del cable, a 200 km por milisegundo (1 ms ≈ 67 km).
- **WUE máximo**, con la refrigeración elegida y el calor del municipio.

Con requisitos imposibles, la página daba un error. Ahora explica cuántos municipios quita cada filtro por sí solo.

<!-- figura: ex-sin-candidatos | Aviso cuando ningún municipio cumple los requisitos -->
![Aviso cuando ningún municipio cumple los requisitos](../capturas/09-sin-candidatos.jpg){ .captura }

Con una renovable mínima del 100 %, ningún municipio pasa. En lugar de un error, el dashboard dice cuántos municipios quita cada filtro por sí solo; aquí, el de renovables los quita todos.

**Veredicto.** <span class="se-queda">Se queda</span>.

## Otros cambios por las pruebas con el usuario { #otros }

| Cambio | Motivo | Decisión |
|---|---|---|
| Sin las secciones de calidad de los modelos ni de previsiones de energía | El dashboard es para el usuario final; la calidad sigue en esta documentación | I14 |
| Selector de idioma: castellano, inglés y catalán | Usuarios de distintos idiomas; los números en el formato de cada uno | I14 |
| El PUE salta al típico de la refrigeración elegida | Se podía elegir inmersión con un PUE de aire, una combinación incoherente | I14 |
| ROI, energía, agua y dimensionamiento en la ficha; demanda a 10 años en el simulador | La revisión frente al enunciado encontró dos preguntas sin respuesta en pantalla | I16 |
| Parecido al mercado en la ficha | El enunciado pide aprendizaje automático y el clasificador solo validaba desde fuera | I17 |
| Costes a todo el ancho, debajo del mapa | En la columna de la ficha obligaban a bajar mucho y los gráficos quedaban pequeños | I23 |
| Ranking que cabe a lo ancho y puestos sin empates | Muchos municipios compartían puesto y la tabla se salía de la pantalla | I25, I28 |
| Datos procesados dentro del repositorio | El profesorado tiene que poder abrir el dashboard tras clonar, sin claves; el JSON de PeeringDB no se sube porque lleva datos de contacto | I29 |

## Pendiente { #pendiente }

En la sección 03, el gráfico «Nota por dimensión» rotula solo algunas de las siete barras (las demás se ven, pero sin su nombre). Se ve en la [captura del simulador](../manual/dashboard.md#simulador).
