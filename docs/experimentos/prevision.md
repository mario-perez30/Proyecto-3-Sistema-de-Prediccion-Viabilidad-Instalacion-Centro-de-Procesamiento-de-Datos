# Experimentos · Previsión eléctrica

Todos los experimentos de esta página usan la misma **validación con origen móvil**: 12 cortes consecutivos de 30 días (del 28-11-2025 al 22-11-2026, 360 días predichos) para el corto plazo y 3 cortes de 24 meses para el largo. Un modelo solo se acepta si mejora a los **modelos ingenuos** (el mismo día de la semana anterior y el mismo día del año anterior). Cifras de `models/consumo`, `models/punta` y `models/precio`.

## P1 · Temperatura en el modelo de consumo { #temperatura }

**Pregunta.** El primer modelo fallaba sobre todo en verano: un 5,6 % de error en septiembre frente a un 1,9 % en octubre, con los peores días en la ola de calor del 4 al 8 de septiembre de 2026. ¿Mejora la previsión si se añade la temperatura? (hipótesis H3)

**Qué se hizo.** Se descargó la temperatura de AEMET de una estación por comunidad, ponderada por la demanda de cada comunidad. Como la temperatura **futura** no se conoce, se compararon cuatro formas de usarla:

| Variante | Temperatura en los días a predecir | MAPE días 1-7 | MAPE días 8-30 |
|---|---|---|---|
| Sin temperatura | — | 2,51 % | 3,99 % |
| Temperatura normal desde el día 1 | La media histórica de esa fecha | 2,99 % | 3,44 % |
| **Previsión a 7 días y normal después** | La previsión de AEMET los 7 primeros días | **1,82 %** | **3,28 %** |
| Temperatura real (máximo teórico) | La observada; en la práctica no se conoce | 1,82 % | 2,47 % |

**Resultado.**

| Modelo | MAPE | MASE |
|---|---|---|
| **Gradient boosting con previsión a 7 días** | **2,94 %** | **0,71** |
| Gradient boosting sin temperatura | 3,65 % | 0,88 |
| Ingenuo semanal | 5,69 % | 1,37 |
| Ingenuo anual | 4,89 % | 1,18 |

- La temperatura **reduce el error un 19 %** frente al mismo modelo sin ella, y un 48 % frente al ingenuo semanal.
- Usar la temperatura normal desde el primer día **empeora** la primera semana: cuando hace un tiempo anormal, la normal engaña al modelo más que no usar ninguna.
- En el backtesting, la «previsión» de los 7 primeros días es la temperatura observada, una aproximación optimista; en producción se usa la previsión real que el ETL descarga cada día.

**Veredicto.** <span class="se-queda">Se queda</span> la previsión a 7 días y la normal después. <span class="se-va">Se va</span> la temperatura normal desde el día 1.

![Temperatura y demanda](../figuras/10_temperatura_demanda.png)

## P2 · La punta y los veranos anómalos { #punta }

**Pregunta.** ¿Sirve la misma receta para la **potencia punta**, la hora de máxima demanda?

**Resultado.** No del todo. En la punta, suponer un tiempo normal a partir del día 8 **empeora** el modelo: la punta depende tanto del calor que, en un verano anómalo como el de 2026, la infravalora (sesgo del −4,8 %).

| Variante | MAPE días 1-7 | MAPE días 8-30 | MAPE total |
|---|---|---|---|
| **Temperatura los días 1-7 y sin ella después** | **2,78 %** | **5,92 %** | **5,19 %** |
| Temperatura prevista a 7 días y normal después | 2,78 % | 6,87 % | 5,91 % |
| Sin temperatura | 3,90 % | 5,92 % | 5,45 % |
| Ingenuo semanal | 4,04 % | 6,26 % | 5,74 % |

Se probó también a **mantener durante unos días la anomalía de temperatura** de la última semana: mejoraba poco la punta y empeoraba el consumo.

**Veredicto.** <span class="con-cambios">Con cambios</span>: un **modelo por horizonte** (`ModeloPorHorizonte`), con temperatura los 7 primeros días y sin ella después; el segundo conserva en sus retardos si el periodo está siendo anómalo. <span class="se-va">Se va</span> mantener la anomalía.

## P3 y P4 · El precio a 10 años { #precio }

**Pregunta.** ¿Qué modelo da una previsión del precio a 10 años que se pueda usar para el OPEX?

| Modelo | MAE a 24 meses | Intervalo a 10 años |
|---|---|---|
| Holt-Winters amortiguado | 35,7 €/MWh | De 3 a **más de 7.000 €/MWh** |
| **AR(1) con reversión a la media** | **31,6 €/MWh** | 23-153 €/MWh desde 2030 |
| Ingenuo anual | 29,0 €/MWh | Repetiría el último año para siempre |

**Resultado.** Ningún modelo estadístico predice bien el precio a 24 meses: la validación (2023-2026) incluye la salida de la crisis del gas y la subida de 2026. El ingenuo anual tiene menos error a 24 meses, pero no sirve a 10 años.

**Veredicto.** <span class="se-va">Se va</span> Holt-Winters, por su intervalo. <span class="se-queda">Se queda</span> la **reversión a la media**, que tiene sentido económico (los precios extremos vuelven a su media) y da un intervalo acotado. A corto plazo, el gradient boosting mejora a los ingenuos, sobre todo en los errores grandes (RMSE un 11 % menor), aunque mucho menos que en la demanda: el precio depende del viento, el sol y el gas, que el modelo no conoce.

![Previsión del precio a 10 años](../figuras/08_prevision_precio.png)

## P5 · ¿Competir con la previsión de REE? { #ree }

**Pregunta.** REE publica su propia previsión de la demanda peninsular hora a hora. ¿Prevé mejor nuestro modelo la punta del día siguiente?

| Previsión a 1 día (últimos 60 días) | MAE | MAPE |
|---|---|---|
| **Previsión oficial de REE** | **265 MW** | **0,78 %** |
| Modelo propio con la temperatura del día | 700 MW | 2,04 % |

**Resultado.** REE es claramente mejor a 1 día: usa información que no es pública, como la previsión meteorológica horaria y la demanda en tiempo real.

**Veredicto.** <span class="se-va">Se va</span> la idea de competir a 1 día. El modelo propio se queda para los horizontes que REE **no publica** (30 días y 10 años), que son los que importan para decidir dónde poner un CPD.

## Otras decisiones de modelado { #otras }

| Decisión | Motivo |
|---|---|
| Modelar el **logaritmo** de la demanda | Estabiliza la varianza y convierte los errores en relativos |
| No usar logaritmos ni MAPE en el precio diario | Desde 2024 hay días a 0 €/MWh y horas negativas |
| Variables de **eventos** (confinamiento, crisis del gas, excepción ibérica, apagón) | Son periodos anómalos que el modelo no puede deducir solo |
| Medias móviles calculadas sobre la serie desplazada un día | Evita la **fuga de información**; un test lo comprueba |

Más detalle en el [informe de análisis](../04_analisis_datos.md#47-modelos-predictivos).
