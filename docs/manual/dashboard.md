# 3 · Usar el dashboard

Con el entorno activado, arranca el dashboard desde la carpeta del proyecto:

```bash
streamlit run app.py
```

Se abre en <http://localhost:8501>. Es **una sola página**: arriba la portada y, bajando, tres secciones. A la izquierda está la barra lateral, donde se describe el CPD.

<!-- figura: manual-portada | Portada del dashboard -->
![Portada del dashboard](../capturas/01-portada.jpg){ .captura }

## 1 · Describe el CPD en la barra lateral { #barra-lateral }

<!-- figura: manual-barra-lateral | Barra lateral con todos los bloques abiertos -->

<div class="grid" markdown>

![Barra lateral con todos los bloques abiertos](../capturas/02-barra-lateral.jpg){ .captura width="300" }

<div markdown>

**Idioma.** Arriba del todo: castellano, English o català. Cambiarlo conserva todo lo que hayas elegido.

**CPD a instalar** (siempre a la vista):

- **Tamaño de referencia**: edge (1 MW), empresa (10 MW) o hyperscale (100 MW). Rellena la potencia, el factor de carga, el Tier y la refrigeración típicos.
- **Potencia TI (MW)**: la potencia de los equipos informáticos. Por defecto, 50 MW.

**Zona**: comunidades y provincias. Vacío = toda España. Con una zona elegida, la nota compara **solo los municipios de esa zona**.

**Detalles técnicos del CPD** (plegado): PUE, factor de carga, nivel Tier y refrigeración. Al cambiar la refrigeración, el PUE salta al típico (aire 1,50; evaporativa 1,25; adiabática 1,30; inmersión 1,08) y después se puede retocar.

**Requisitos del CPD** (plegado): renovable mínima de la comunidad, latencia máxima al punto neutro y WUE máximo. Los municipios que no los cumplen quedan excluidos. Vacío = sin requisito.

**Costes** (plegado): suelo comprado o alquilado, vida útil, ingreso por alquiler de potencia (para el ROI) y escenario de crisis eléctrica tipo 2022.

**Filtros** (plegado): habitantes mínimos del municipio y a 50 km (0 = sin filtro) y «Solo sistema peninsular».

</div>

</div>

Cualquier cambio recalcula al momento la nota de los 8.132 municipios.

## 2 · Explora el mapa { #mapa }

La sección **01 · Explora el mapa** es la entrada principal.

<!-- figura: manual-mapa | Mapa de municipios coloreado por la nota -->
![Mapa de municipios coloreado por la nota](../capturas/03-mapa.jpg){ .captura }

- **Colorear por**: la nota global de 1 a 10 o la nota 0-100 de una dimensión (por ejemplo, conectividad o agua).
- **Colores**: de rojo (menos viable) a verde (más viable), con la leyenda debajo del mapa. **Gris** = municipio excluido por los filtros o los requisitos.
- **Modo daltónico**: cambia la escala a morado-amarillo (*viridis*), legible con cualquier tipo de daltonismo.
- **Ver CPD reales**: pinta en rosa los 69 CPD de PeeringDB, para comparar la nota con el mercado.
- **Navegar**: rueda del ratón para acercar y arrastrar para moverse. Canarias está en el recuadro de abajo a la izquierda. No se puede alejar más allá de España.

<!-- figura: manual-mapa-cpd-reales | Mapa con los CPD reales -->
![Mapa con los CPD reales](../capturas/04-mapa-cpd-reales.jpg){ .captura }

## 3 · Abre la ficha de un municipio { #ficha }

**Haz clic en un municipio** del mapa o escribe su nombre en **Buscar municipio** y elígelo en **Resultados**. A la derecha aparece su ficha:

<!-- figura: manual-ficha | Ficha de Tres Cantos -->
![Ficha de Tres Cantos](../capturas/05-ficha.jpg){ .captura }

| Elemento | Qué dice |
|---|---|
| **Nota (1-10)** y **puesto** | Viabilidad del municipio para el CPD configurado, comparada con el resto de candidatos. Pasa el ratón por el «?» para ver la puntuación 0-100 |
| **Parecido al mercado** | Cuánto se parece a los municipios que ya tienen CPD, según el modelo de aprendizaje automático, y su lectura: «zona consolidada» (buena nota y ya hay mercado) o «posible oportunidad» (buena nota y poco mercado) |
| **Punto fuerte y punto débil** | La dimensión con mejor y peor nota |
| **Radar** | Las siete dimensiones de 0 a 100 |
| **Contexto del municipio** | Datos que no entran en la nota pero ayudan a valorar el sitio: humedad, racha máxima de viento, paro registrado, mayores de 65, renta por persona y, si se han descargado, zonas inundables |

## 4 · Revisa los costes { #costes }

Debajo del mapa, a todo el ancho, aparecen los costes del CPD **en el municipio elegido**:

<!-- figura: manual-costes | Costes en Tres Cantos -->
![Costes en Tres Cantos](../capturas/06-costes.jpg){ .captura }

- **CAPEX**, **OPEX del año 1**, **coste de la vida útil** y **CO₂ al año**, cada uno con su intervalo del 90 %.
- **CAPEX y OPEX por partidas**: dónde se va el dinero. En casi todos los casos manda el edificio en el CAPEX y la energía en el OPEX.
- **OPEX a lo largo de la vida útil**: la línea central y la banda entre el precio eléctrico bajo y el alto.
- **Retorno de la inversión**: ROI en la vida útil y años para recuperar el CAPEX, con el ingreso por kW del bloque «Costes».
- **Recursos y dimensionamiento**: energía y agua al año, plantilla, parcela, racks y servidores.
- **Avisos de encaje** (si los hay): subestación de 400 kV lejana, conexión eléctrica costosa, riesgo hídrico con refrigeración evaporativa o refuerzo sísmico.

## 5 · Compara en el ranking { #ranking }

La sección **02 · Los mejores municipios** muestra los 150 mejores candidatos con su nota y la de cada dimensión.

<!-- figura: manual-ranking | Ranking de los mejores municipios -->
![Ranking de los mejores municipios](../capturas/07-ranking.jpg){ .captura }

- Arriba: número de **candidatos**, el **mejor municipio** y la **validación** con los CPD reales (percentil mediano de los municipios que ya tienen CPD y cuántos están en el 25 % superior).
- **Descargar los 150 mejores** o **todos los municipios** en CSV, con todas las columnas (puntuación 0-100, punto fuerte y débil, motivo de exclusión…). Se abren con Excel.

!!! note "¿Por qué el ranking por defecto no coincide con el de la memoria?"
    En el dashboard, los filtros de habitantes empiezan en 0, así que compiten los 8.132 municipios. La memoria y la línea de comandos usan los mínimos de un CPD grande (5.000 habitantes y 100.000 a 50 km): 1.293 candidatos. Como la nota se calcula entre los candidatos, el orden cambia un poco. Además, la línea de comandos usa un PUE de 1,30 y el dashboard parte de 1,50 (refrigeración por aire). Con esos mínimos en **Filtros** y el PUE en 1,30, el ranking es el de la memoria.

## 6 · Simula los costes y el impacto { #simulador }

La sección **03 · Simulador de costes** se centra en un municipio y su efecto sobre la red eléctrica.

<!-- figura: manual-simulador | Simulador de costes -->
![Simulador de costes](../capturas/08-simulador.jpg){ .captura }

1. Elige el **municipio** (por defecto, el primero del ranking).
2. Lee sus indicadores: nota y puesto, consumo anual y potencia máxima, **coste de la energía del año 1** (con su rango; es la misma cifra que la partida «Energía» de la ficha), huella de carbono, **peso en la demanda de su comunidad** y **en la punta nacional**, clima y distancias a la autovía y al aeropuerto.
3. En **Comparar con**, añade otros municipios para verlos lado a lado.
4. Al final, la **demanda eléctrica nacional a 10 años** con su intervalo del 90 % y la misma demanda **sumando el CPD**.

## 7 · Si no queda ningún candidato { #sin-candidatos }

Si los requisitos o los filtros son demasiado exigentes, el dashboard no falla: avisa y dice **cuántos municipios quita cada filtro por sí solo**, para saber cuál relajar.

<!-- figura: manual-sin-candidatos | Aviso sin candidatos -->
![Aviso sin candidatos](../capturas/09-sin-candidatos.jpg){ .captura }

## 8 · Cambia de idioma { #idioma }

El selector de arriba de la barra lateral traduce toda la página, con los números en el formato de cada idioma. Los nombres de municipios, provincias y fuentes no se traducen.

<!-- figura: manual-ingles | Dashboard en inglés -->
![Dashboard en inglés](../capturas/10-ingles.jpg){ .captura }

## Cómo interpretar los resultados { #interpretar }

- La **nota es relativa**: compara cada municipio con los demás candidatos. Si eliges una zona, se recalcula solo con sus municipios: un 8,5 en Andalucía y un 8,5 en Madrid no significan lo mismo.
- Diferencias de **medio punto o menos** no son significativas. Lo prudente es fijarse en grupos de municipios, no en un único ganador.
- El **parecido al mercado no es otra nota**: dice dónde está hoy el mercado, no dónde conviene construir.
- Las **distancias** son en línea recta desde el centro del municipio, no por carretera.
- Los **costes** son órdenes de magnitud para comparar municipios, no un presupuesto. La incertidumbre más grande es el precio de la electricidad.
