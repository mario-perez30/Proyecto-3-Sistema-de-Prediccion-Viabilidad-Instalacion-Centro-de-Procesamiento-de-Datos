# M4 · Validación con CPD reales

## Objetivo

Comprobar con datos reales si las **características territoriales** de un municipio explican dónde ha instalado CPD el mercado, y contrastar el resultado con la nota de viabilidad de [M1](m1-nota-territorial.md). Cubre el objetivo 7 del enunciado (aprendizaje automático).

**No es el modelo principal.** No produce la nota ni el CAPEX/OPEX del dashboard. Es una validación externa con dos preguntas:

1. ¿Los indicadores de silver permiten distinguir los municipios que ya tienen un CPD de los que no, incluso en una comunidad autónoma que el modelo no ha visto?
2. ¿La nota M1 «ve» lo mismo que ve el mercado? Es decir, ¿puntúan más alto los municipios donde ya hay CPD?

- Código: `src/p3_planificacion_cpd/validacion/` (`datos.py`, `modelos.py`, `particion.py`, `entrenar.py`, `metricas.py`, `evaluar.py`, `contraste.py`, `explicabilidad.py`, `figuras.py`, `ejecutar.py`).
- Configuración: `config/validacion.yaml` (semilla, variables excluidas, modelos, hiperparámetros, validación).
- Ejecución: `uv run python -m p3_planificacion_cpd.validacion` (unos 4 minutos).
- Salidas: `reports/metricas/m4_validacion.json` y las figuras `documentacion/img/m4_*.png`.

!!! warning "Cómo leer los resultados"
    Hay **33 municipios positivos de 8.131** (prevalencia 0,41 %), tomados de PeeringDB. Con tan pocas etiquetas, cualquier métrica es ruidosa y los resultados son **indicativos, no concluyentes**. Todo se reporta tal como salió.

## Decisión del modelo

La etiqueta es `hay_cpd` (el municipio contiene al menos un CPD de PeeringDB). Es un problema de clasificación binaria con desbalance extremo y 25 variables numéricas.

| Alternativa | ¿Elegida? | Motivo |
|---|---|---|
| Regresión logística (escalada) | Sí, como modelo lineal de referencia | Interpretable y estable con pocos positivos. Resultado: peor que los árboles en la validación espacial (PR-AUC 0,058 frente a 0,14). Supone relaciones lineales en variables muy asimétricas. |
| Random Forest | Sí | Captura no linealidades e interacciones sin escalar; con `min_samples_leaf = 5` evita hojas de un solo positivo. Empata con HGB. |
| HistGradientBoosting (HGB) | Sí, **elegido como mejor modelo** | El mayor PR-AUC espacial agrupado (0,144), aunque la diferencia con Random Forest (0,141) está **dentro del ruido** de la validación (desviación 0,014 a 0,022). Se elige por el criterio fijado de antemano, no porque la diferencia sea real. Admite SHAP exacto. |
| `DummyClassifier` (prior) | Sí, como suelo | Fija el nivel de «no saber nada»: PR-AUC igual a la prevalencia y ROC-AUC 0,5. |
| Deep learning (redes) | No | 33 positivos no bastan para entrenar una red sin sobreajustar; con datos tabulares los árboles suelen igualarla o superarla, y una red sería opaca. |
| Búsqueda de hiperparámetros (grid o aleatoria) | No | Con 33 positivos, elegir hiperparámetros por validación cruzada sobreajusta a esos 33 casos y la métrica resultante saldría optimista. Se usan valores razonables fijados de antemano y documentados. |
| SVM, k-NN, XGBoost/LightGBM | No | No aportan algo distinto a los tres modelos elegidos para esta pregunta y obligarían a añadir dependencias. |

## Datos de entrada

`data/silver/indicadores.parquet`: 8.131 municipios, 33 con `hay_cpd` (69 instalaciones de PeeringDB con coordenadas, 18 de ellas en la ciudad de Madrid). Los positivos se reparten en solo 9 de las 19 comunidades autónomas: Comunidad de Madrid 8, C. Valenciana 6, Cataluña 5, País Vasco 4, Andalucía 3, Murcia 3, Canarias 2, Baleares 1 y Castilla y León 1 (recuento de `hay_cpd` por `cod_ccaa_ine`).

M1 aporta `data/gold/nota_municipios.parquet` (columna `nota_global`) para el contraste.

## Entrenamiento o calibración

### Variables y exclusiones

Entran **25 variables**: los indicadores numéricos brutos de silver (distancias, coberturas, clima, estrés hídrico, sismicidad, terreno, población, renovables, estudios, salario, precio del suelo y superficie). La selección es automática y cada descarte queda en `variables_descartadas` del JSON con su motivo.

| Excluida | Motivo |
|---|---|
| `n_cpd_existentes`, `hay_cpd`, `dist_cpd_km` | **Fuga de información**: se calculan con los mismos CPD que definen la etiqueta. `dist_cpd_km` es la distancia a la instalación más cercana: en los 33 municipios con CPD tiene una mediana de 2,4 km (la media nacional es de unos 100 km) y delataría la respuesta. |
| `salario_medio_imputado`, `precio_suelo_imputado`, `estres_hidrico_imputado`, `sismicidad_listado` | Marcas de imputación o booleanas derivadas: describen el tratamiento del dato, no el territorio. |
| `lon`, `lat` | Coordenadas: el modelo memorizaría dónde están las ciudades en lugar de aprender por qué. |
| `precio_agua_eur_m3` | Constante (1,09 €/m³ nacional, D103): no aporta información. |
| `estres_hidrico_cat` | Código categórico de la misma medida que `estres_hidrico_score`. |
| `dist_estacion_km` | Artefacto de medida del clima (distancia a la estación AEMET), no un rasgo del territorio. |
| Identificadores (`cod_ine`, `nombre`, provincia y CCAA) | No son indicadores. `cod_ccaa_ine` solo se usa como grupo de la validación. |

**Variables que codifican «ser gran ciudad».** No se han excluido del resultado principal (decidirlo a mano sería elegir el resultado), pero se ha repetido la validación espacial **sin `poblacion_50km` y sin `dist_ixp_km`** (los IXP están en Madrid y Barcelona). Ver [Resultados](#sensibilidad-sin-poblacion-ni-ixp).

### Partición, preprocesado y semilla

- **Validación espacial:** `GroupKFold(5, shuffle=True)` agrupando por comunidad autónoma (`cod_ccaa_ine`, 19 grupos). Ninguna CCAA aparece a la vez en entrenamiento y prueba, así que los municipios vecinos no se filtran de un lado a otro. Un test lo comprueba.
- **Comparación:** `StratifiedKFold(5, shuffle=True)`, que mezcla municipios de la misma CCAA entre entrenamiento y prueba y sirve para medir cuánto infla la métrica ignorar la geografía.
- **Repeticiones:** 5 repeticiones con particiones distintas (semilla 42 + repetición), es decir 25 folds por modelo y tipo de partición. Con 33 positivos, una sola partición depende demasiado del azar: probando 6 semillas de `GroupKFold`, el número de positivos por fold de prueba osciló entre 0 y 15.
- **Todo dentro de un `Pipeline`:** imputación por mediana (solo `crecimiento_10a_pct` tiene 14 nulos), escalado estándar solo para la logística y clasificador. Se reajusta en cada fold, sin fuga del conjunto de prueba (hay un test que lo verifica).
- **Semilla fija** (42) en `config/validacion.yaml` para particiones, modelos y muestreo; dos ejecuciones dan exactamente las mismas métricas (comprobado comparando los JSON).
- **Desbalance:** `class_weight="balanced"` (`"balanced_subsample"` en el Random Forest). Los pesos evitan que el modelo se limite a predecir «no» siempre.

### Hiperparámetros (fijados, sin búsqueda)

| Modelo | Hiperparámetros |
|---|---|
| Baseline | `DummyClassifier(strategy="prior")` |
| Logística | `C = 1,0`, `max_iter = 2000`, `class_weight="balanced"` (regularización L2 por defecto) |
| Random Forest | `n_estimators = 300`, `min_samples_leaf = 5`, `max_features="sqrt"`, `class_weight="balanced_subsample"` |
| HGB | `max_iter = 200`, `learning_rate = 0.05`, `max_depth = 3`, `min_samples_leaf = 20`, `l2_regularization = 1,0`, `class_weight="balanced"`, sin parada temprana |

Son valores conservadores (árboles poco profundos, regularización) pensados para pocos positivos.

### Métricas

- **ROC-AUC**: mide el orden global; con un 0,4 % de positivos es optimista, porque los 8.000 negativos fáciles la inflan.
- **PR-AUC (average precision)**: la métrica principal. Su referencia es la **prevalencia** (0,0041), no 0,5.
- **recall@top-100**: fracción de los 33 CPD que caen entre los 100 municipios con mayor probabilidad (1,2 % del territorio). En cada fold se usa el mismo porcentaje del fold; en el agrupado, exactamente 100.
- Se reportan de dos maneras: **por fold** (media ± desviación sobre 25 folds) y **agrupada** (se juntan las predicciones fuera de muestra de las 5 particiones de una repetición y se calcula una sola métrica sobre los 8.131 municipios; media ± desviación entre las 5 repeticiones).

## Resultados

Las cifras salen de `reports/metricas/m4_validacion.json`. Prevalencia base: **0,0041**.

### Validación espacial (GroupKFold por CCAA)

| Modelo | ROC-AUC por fold | PR-AUC por fold | recall@top-k por fold | ROC-AUC agrupado | PR-AUC agrupado | recall@100 agrupado |
|---|---|---|---|---|---|---|
| Baseline (prevalencia) | 0,500 ± 0,000 | 0,007 ± 0,007 | 0,012 ± 0,001 | n/a | 0,003 (= prevalencia) | n/a |
| Regresión logística | 0,916 ± 0,077 | 0,160 ± 0,159 | 0,267 ± 0,286 | 0,893 ± 0,019 | 0,058 ± 0,012 | 0,224 ± 0,097 |
| Random Forest | 0,963 ± 0,026 | 0,224 ± 0,122 | 0,349 ± 0,233 | 0,968 ± 0,002 | 0,141 ± 0,022 | 0,358 ± 0,040 |
| **HGB (elegido)** | 0,942 ± 0,062 | 0,237 ± 0,139 | 0,418 ± 0,308 | 0,951 ± 0,012 | **0,144 ± 0,014** | 0,358 ± 0,101 |

### Validación aleatoria (StratifiedKFold)

| Modelo | ROC-AUC por fold | PR-AUC por fold | recall@top-k por fold | ROC-AUC agrupado | PR-AUC agrupado | recall@100 agrupado |
|---|---|---|---|---|---|---|
| Baseline (prevalencia) | 0,500 ± 0,000 | 0,004 ± 0,000 | 0,012 ± 0,000 | n/a | 0,004 (= prevalencia) | n/a |
| Regresión logística | 0,946 ± 0,058 | 0,220 ± 0,110 | 0,471 ± 0,159 | 0,945 ± 0,003 | 0,154 ± 0,011 | 0,479 ± 0,040 |
| Random Forest | 0,966 ± 0,046 | 0,271 ± 0,131 | 0,516 ± 0,171 | 0,966 ± 0,014 | 0,223 ± 0,025 | 0,509 ± 0,025 |
| HGB | 0,968 ± 0,031 | 0,292 ± 0,138 | 0,490 ± 0,165 | 0,964 ± 0,007 | 0,229 ± 0,039 | 0,479 ± 0,089 |

![Comparación de la validación espacial y la aleatoria](../img/m4_cv_comparacion.png)

![Curvas precisión-recall con predicciones espaciales fuera de muestra](../img/m4_curvas_pr.png)

**Lectura:**

- **Sí hay señal.** Con validación espacial, HGB y Random Forest ordenan los municipios con un ROC-AUC de 0,95 a 0,97 y un PR-AUC agrupado de unos 0,14, es decir, **unas 35 veces la prevalencia** (0,0041). Alrededor del 36 % de los CPD (12 de 33) caen entre el 1,2 % de municipios con más probabilidad, frente a un 1,2 % esperable al azar. Predicen mejor que el baseline.
- **Pero la precisión es baja en términos absolutos.** Un PR-AUC de 0,14 significa que, recorriendo el ranking, la mayoría de los municipios señalados no tiene CPD en PeeringDB. El modelo sirve para acotar candidatos, no para decidir.
- **Ignorar la geografía infla las métricas.** Pasar de validación espacial a aleatoria sube el PR-AUC agrupado de 0,14 a 0,22 y el recall@100 de 0,36 a 0,48-0,51 (en la logística, de 0,058 a 0,154). El ROC-AUC casi no cambia. Es el efecto esperable cuando los municipios vecinos comparten características y destino, y justifica haber usado la partición por CCAA como resultado principal.
- **Los folds espaciales son muy ruidosos.** La desviación por fold del PR-AUC (0,12 a 0,16) es del orden de la propia media, porque el número de positivos de cada fold depende de qué CCAA caigan en él (en las 25 particiones usadas todos los folds tuvieron al menos un positivo).
- **PR-AUC por fold y agrupado no coinciden** (0,24 frente a 0,14 en HGB). Una explicación probable (no comprobada): el promedio por fold se ve favorecido por folds con pocos municipios y alta proporción de positivos, mientras que el agrupado compara probabilidades calculadas por modelos distintos en cada fold, que no están perfectamente calibradas entre sí. Se considera más fiable el agrupado, que es el comparable con la prevalencia global. El agrupado del baseline no es interpretable (su probabilidad constante cambia de un fold a otro): por eso se muestra su PR-AUC como la prevalencia.
- **El mejor modelo no está claramente por encima del segundo.** HGB y Random Forest quedan empatados en PR-AUC agrupado (0,144 y 0,141, desviaciones de 0,014 y 0,022).

### Sensibilidad: sin población ni IXP

Misma validación espacial quitando `poblacion_50km` y `dist_ixp_km`:

| Modelo | ROC-AUC agrupado | PR-AUC agrupado | recall@100 agrupado |
|---|---|---|---|
| Regresión logística | 0,893 | 0,061 | 0,261 |
| Random Forest | 0,974 | 0,150 | 0,382 |
| HGB | 0,966 | 0,140 | 0,412 |

El rendimiento **no cae**: el modelo reconstruye «ser gran ciudad» con otras variables (superficie, aeropuerto, autopista, suelo industrial). Por eso la señal no se debe interpretar como «los CPD se instalan donde hay población», sino como «donde hay un conjunto de infraestructuras propio de zonas urbanas e industriales».

### Explicabilidad (SHAP)

SHAP (`TreeExplainer`) sobre HGB reentrenado con los 8.131 municipios, en la escala de **log-odds** de «hay CPD». La aditividad se comprueba (error máximo 1e-14).

![Importancia de las variables con SHAP](../img/m4_shap.png)

| Variable | % de la importancia | Relación valor-SHAP (Spearman) |
|---|---|---|
| `superficie_km2` | 16,3 | +0,93 (municipios grandes) |
| `dist_aeropuerto_km` | 11,3 | −0,59 (cerca del aeropuerto) |
| `dist_autopista_km` | 8,6 | −0,57 (cerca de una autopista) |
| `dist_subestacion_220kv_km` | 8,1 | −0,27 (cerca de una subestación) |
| `pct_suelo_industrial` | 7,9 | +0,38 |
| `pct_renovable` | 6,1 | −0,64 |
| `pendiente_media_pct` | 4,8 | −0,78 (terreno llano) |
| `crecimiento_10a_pct` | 4,7 | −0,28 |
| `poblacion_50km` | 3,4 | +0,61 |

Se leen así:

- **Infraestructura y terreno.** Acercarse a aeropuerto, autopista y subestación de 220 kV, más suelo industrial y menos pendiente, empuja hacia «hay CPD». Es coherente con las dimensiones de logística, energía y terreno de M1.
- **`superficie_km2` encabeza la lista**, algo inesperado: no es un criterio de ubicación de un CPD. El gráfico muestra sobre todo un efecto de descarte: los municipios muy pequeños (la mediana de España es de 35 km², la de los municipios con CPD de 58 km²) reciben contribuciones muy negativas. Es una señal de que parte de lo aprendido es «tamaño del municipio», no un rasgo del sitio.
- **`pct_renovable` con signo negativo** no significa que la energía limpia aleje los CPD: es un valor por CCAA y la mayoría de los positivos está en comunidades con bajo porcentaje renovable (Cataluña 18 %, C. Valenciana 20 %, País Vasco 17 %, Baleares 14 %, Canarias 21 %). Aquí la variable identifica regiones, no mide un criterio de decisión.
- **`poblacion_50km` solo pesa un 3,4 %**, mucho menos que lo que cabría esperar si el modelo se limitara a «gran ciudad».
- Hay variables correlacionadas entre sí (distancias, coberturas, clima): SHAP reparte su importancia entre ellas y el orden exacto es poco estable.

Este SHAP describe el modelo reentrenado con todos los datos (en muestra), no su comportamiento fuera de muestra. Los valores describen cómo el modelo usa cada variable, **no relaciones causales**.

## Contraste con M1

La nota global de M1 se usa como puntuación de `hay_cpd`, sin entrenar nada, y se compara con la probabilidad fuera de muestra (validación espacial, media de las 5 repeticiones) de HGB.

| Puntuación | ROC-AUC | PR-AUC | recall@100 |
|---|---|---|---|
| Nota global M1 | 0,795 | 0,056 | 0,157 |
| HGB (validación espacial, agrupado) | 0,951 | 0,144 | 0,358 |
| Prevalencia / azar | 0,5 | 0,004 | 0,012 |

- La nota M1 **sí ordena a favor de los CPD reales**: la nota media de los municipios con CPD es 6,7 frente a 5,71 en el resto, y su ROC-AUC (0,795) está claramente por encima del azar, **sin haber visto jamás una etiqueta**. PR-AUC 0,056 es unas 14 veces la prevalencia.
- **Es peor que el clasificador supervisado** (menos de la mitad de PR-AUC y de recall@100). Es lo esperable: M1 mide qué tan favorable es el territorio con pesos neutros, mientras que el modelo aprende directamente dónde están los 33 CPD.
- **La correlación de Spearman entre la probabilidad del modelo y la nota M1 es baja: 0,21** (0,22 con el modelo reentrenado en muestra). Ambos coinciden en 28 municipios de sus 100 primeros (aproximación, porque la nota tiene un decimal y hay muchos empates). Apuntan, por tanto, a conjuntos de municipios solo en parte coincidentes.
- Esa diferencia no indica por sí sola que M1 esté mal: una posible explicación es que la nota premia dimensiones (clima fresco, renovables, agua) que no distinguen dónde hay CPD hoy, mientras que el modelo ML aprende «dónde hay CPD», que seguramente depende también de la demanda y de la historia de cada ciudad, factores que ningún indicador recoge.

![Contraste de la nota M1 y la probabilidad del modelo](../img/m4_m1_contraste.png)

## Limitaciones

- **Pocas etiquetas.** 33 positivos: todas las métricas tienen mucha varianza (desviaciones comparables a las medias en PR-AUC por fold) y un solo municipio cambia el recall@100 en 3 puntos. No hay conjunto de prueba aparte; las cifras son de validación cruzada y no se ha ajustado ningún hiperparámetro con ellas, pero el criterio para elegir el mejor modelo sí las usa.
- **La etiqueta es incompleta.** PeeringDB lista voluntariamente 72 instalaciones (69 con coordenadas), muchas menos que los CPD reales; hay CPD sin registrar entre los «negativos». Eso castiga la precisión medida: parte de los «falsos positivos» del modelo pueden ser CPD reales no registrados.
- **Sesgo hacia las grandes ciudades.** Los positivos se concentran en el área de Madrid, Barcelona, Valencia, Sevilla, Murcia y Bilbao. El modelo aprende la geografía del mercado actual, no la idoneidad del sitio. Aun excluyendo población e IXP, sigue encontrando proxies urbanos.
- **Variables a nivel de CCAA** (`pct_renovable`, `salario_medio_eur`, `pct_estudios_superiores`) no varían dentro de una comunidad: sirven en parte para identificarla. Con la partición por CCAA no pueden memorizarse, pero tampoco aportan información municipal.
- **Correlación no es causalidad.** Que el modelo asocie cercanía a un aeropuerto con «hay CPD» no demuestra que el aeropuerto atraiga CPD. Es más plausible que ambos coincidan por estar en zonas urbanas e industriales (hipótesis, no comprobada aquí).
- **Alcance del contraste con M1.** M1 no está diseñada para predecir dónde hay CPD, sino cuánto favorece el territorio; que coincida solo en parte con el mercado no es un error de M1 ni permite recalibrarla con estos 33 casos sin riesgo de sobreajuste.
- **Descarte de la validación espacial más estricta.** Con 19 CCAA y positivos en 9, no se ha hecho validación «dejar una CCAA fuera»: dejar fuera Madrid eliminaría 8 de los 33 positivos del entrenamiento.

## Decisiones relacionadas

Ver la [bitácora](../bitacora.md) (D144 a D151) y, para las variables, [Datos](../datos.md).
