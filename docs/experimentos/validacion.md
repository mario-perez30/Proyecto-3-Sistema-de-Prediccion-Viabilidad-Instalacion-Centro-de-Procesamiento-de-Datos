# Experimentos · Validación con aprendizaje automático

**Pregunta** (hipótesis H5): ¿permiten los indicadores territoriales distinguir los municipios que ya tienen un CPD de los que no, incluso en una comunidad que el modelo no ha visto? Y, si es así, ¿aprende el modelo la idoneidad del sitio o solo que los CPD están en las ciudades?

Código en `src/cpd/validacion/`, métricas en `models/validacion/metricas.json`; se lanza con `python -m cpd validar`.

## Montaje del experimento { #montaje }

| Pieza | Elección | Por qué |
|---|---|---|
| Etiqueta | `hay_cpd`: el municipio tiene al menos un CPD | Es lo único observable sobre la viabilidad |
| Positivos | 51 municipios de 8.132 (prevalencia del 0,63 %) | Datos muy desequilibrados |
| Variables | Indicadores territoriales, sin los que filtran la etiqueta, las coordenadas, la nota ni el CPD hipotético | Evitar la fuga de información |
| Métrica principal | **PR-AUC** | Con tan pocos positivos, el ROC-AUC sale alto con facilidad; la referencia del PR-AUC es la prevalencia, no 0,5 |
| Validación | **5 particiones agrupadas por comunidad**, repetidas 5 veces | Ninguna comunidad está a la vez en entrenamiento y prueba |
| Preprocesado | Imputación por mediana y escalado dentro de un `Pipeline` | Se reajusta en cada partición, sin filtrar información de la prueba |

<!-- diagrama: cv-espacial | Validación cruzada espacial: se aparta una comunidad entera cada vez -->
```mermaid
flowchart LR
    A[8.132 municipios<br/>de 19 comunidades] --> B[5 grupos de<br/>comunidades]
    B --> C[Entrenar con 4 grupos]
    C --> D[Predecir el grupo apartado:<br/>comunidades no vistas]
    D -->|se repite con<br/>cada grupo| C
    D --> E[Probabilidades<br/>fuera de muestra]
    E --> F[PR-AUC, ROC-AUC<br/>y recall en el top 100]
```

A diferencia de una validación cruzada normal, aquí se separan **comunidades enteras**: cuando el modelo predice Madrid, no ha visto ningún municipio madrileño. Así no puede aprovechar que los vecinos de un municipio con CPD se le parecen. Todo se repite 5 veces con semillas distintas.

## V1 · Tres clasificadores frente a la prevalencia { #modelos }

| Modelo | ROC-AUC espacial | **PR-AUC espacial** | Recall en los 100 más probables |
|---|---|---|---|
| Referencia: predecir la prevalencia | 0,31 | 0,005 | 0,6 % |
| Regresión logística | 0,90 | 0,256 | 37 % |
| **Random Forest** | **0,95** | **0,274** | **51 %** |
| Gradient boosting | 0,93 | 0,260 | 49 % |

**Resultado.** Hay **señal muy por encima del azar** aun en comunidades no vistas: un PR-AUC de 0,274 es unas 44 veces la prevalencia. Pero la precisión absoluta es baja: entre los 100 municipios más probables están unos 26 de los 51 con CPD.

| Alternativa | Veredicto | Motivo |
|---|---|---|
| Random Forest | <span class="se-queda">Se queda</span> | Mejor PR-AUC espacial, criterio fijado de antemano |
| Redes neuronales | <span class="se-va">Se va</span> | Con 51 positivos sobreajustarían y no se podrían explicar |
| Búsqueda de hiperparámetros | <span class="se-va">Se va</span> | Con tan pocos positivos, elegirlos por validación cruzada sobreajusta; se fijan antes |

<!-- figura: curvas-pr | Curvas de precisión y exhaustividad de los clasificadores -->
![Curvas PR de la validación espacial](../figuras/13_validacion_pr.png)

Cada curva muestra la precisión (de los municipios señalados, cuántos tienen CPD) frente a la exhaustividad o *recall* (de los que tienen CPD, cuántos se señalan). La línea discontinua de abajo es la prevalencia, lo que se obtiene al azar. El Random Forest (verde) se mantiene por encima más tiempo; el área bajo cada curva es el PR-AUC de la tabla.

<!-- figura: cv-espacial-aleatoria | Métricas con validación espacial frente a aleatoria -->
![Validación cruzada espacial frente a aleatoria](../figuras/13_validacion_cv.png)

Rojo, validación espacial; azul, aleatoria; las líneas negras son la variación entre repeticiones. En PR-AUC (derecha) la aleatoria es siempre más alta: mide mal porque el modelo ve vecinos del municipio que predice.

## V2 · Validación espacial frente a aleatoria { #espacial }

**Pregunta.** ¿Cuánto engaña una validación cruzada aleatoria, que ignora la geografía?

**Resultado.** La partición aleatoria da un PR-AUC de **0,35** en la regresión logística frente a **0,26** con la espacial: con la aleatoria, el modelo ve vecinos del municipio de prueba al entrenar y parece mejor de lo que es.

**Veredicto.** <span class="se-queda">Se queda</span> la validación espacial como la medida oficial.

## V3 · Ampliar la etiqueta con OpenStreetMap { #etiqueta }

**Problema.** PeeringDB solo recoge centros de colocación: con 34 municipios positivos, en 9 comunidades, las métricas tenían mucha varianza y 4 de las 25 particiones no tenían ningún positivo.

**Qué se hizo.** Se unieron los CPD de OpenStreetMap (`telecom=data_center` y `building=data_center`), descartando los que estaban a menos de 500 m de uno de PeeringDB: **145 centros**, 99 en municipios españoles.

**Resultado.** De 34 a **51 municipios positivos** (+50 %) en 14 comunidades, y las 25 particiones tienen positivos.

**Veredicto.** <span class="se-queda">Se queda</span>.

## V4 · ¿Aprende idoneidad o solo «gran ciudad»? { #sensibilidad }

**Qué se hizo.** Se repitió la validación espacial **sin** la población a 50 km ni la distancia al punto neutro, las variables que más claramente dicen «gran ciudad».

**Resultado.** El PR-AUC casi no cambia (Random Forest 0,282; logística 0,262). El modelo reconstruye la señal urbana con otras variables: densidad, aeropuerto, suelo industrial. SHAP lo confirma: las variables que más pesan son la población, el suelo industrial, la densidad y las distancias al aeropuerto y a la autovía.

**Conclusión.** El clasificador aprende **dónde está hoy el mercado**, no la idoneidad del sitio. Por eso se muestra en el dashboard como **parecido al mercado**, junto a la nota y no mezclado con ella: una nota alta con un parecido bajo puede ser una oportunidad (buen sitio sin competencia) o un aviso (algo que la nota no ve).

<!-- figura: shap-validacion | Importancia de las variables del Random Forest (SHAP) -->
![SHAP del Random Forest](../figuras/13_validacion_shap.png)

Las variables de arriba son las que más mueven la predicción. Los puntos rosas a la derecha (valores altos que empujan hacia «hay CPD») en población, suelo industrial y densidad confirman que el modelo reconoce el tamaño urbano; en las distancias al aeropuerto y a la autovía, los valores bajos (cerca) empujan hacia «hay CPD».

## V5 · Variables de contexto en el clasificador { #contexto }

**Qué se hizo.** Se probaron como variables la humedad, el viento, la edad, la renta y el paro (decisión I19).

**Resultado.** El PR-AUC espacial del Random Forest **bajó de 0,274 a 0,255** y el mejor modelo pasaba a ser la regresión logística: el paro en cifras absolutas repite el tamaño urbano.

**Veredicto.** <span class="se-va">Se va</span>: se excluyen del clasificador con ese motivo registrado.

## Fuga de información detectada { #fuga }

Al regenerar las probabilidades se vio que la **nota de 1 a 10** entraba como variable del clasificador. Era una fuga: el contraste entre la nota y el modelo dejaba de ser independiente. Se excluyó (decisión I17).

## Contraste con la nota { #contraste }

| Medida | Valor |
|---|---|
| ROC-AUC de la puntuación 0-100 usada como clasificador | 0,87 |
| Recall en sus 100 primeros municipios | 17,6 % (1,2 % al azar) |
| Puntuación media de los municipios con CPD y sin CPD | 63,5 y 46,9 |
| Correlación de Spearman entre la nota y la probabilidad del modelo | 0,39 |

<!-- figura: contraste-nota | La nota de Emplaza frente al modelo de aprendizaje automático -->
![Contraste entre la nota y el clasificador](../figuras/13_validacion_contraste.png)

A la izquierda, cada municipio según su nota (eje horizontal) y su probabilidad en el clasificador (eje vertical); los rojos tienen CPD y se concentran arriba a la derecha. A la derecha, la distribución de la nota de los municipios sin CPD y con CPD: la caja de los segundos está claramente más arriba (medianas de unos 46 y 66).

La nota y el clasificador **coinciden solo en parte**, y es lo esperable: la nota premia el clima fresco y el agua abundante, que convienen a un CPD nuevo, mientras que el mercado actual se ha instalado cerca de los clientes, en Madrid y Barcelona.

Más detalle en el [informe de análisis](../04_analisis_datos.md#413-validacion-con-cpd-reales-clasificador-y-shap-m4).
