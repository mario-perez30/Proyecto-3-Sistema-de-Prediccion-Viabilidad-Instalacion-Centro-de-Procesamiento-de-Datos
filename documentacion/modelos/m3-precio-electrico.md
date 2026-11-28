# M3 · Precio eléctrico

Previsión del precio del mercado eléctrico mayorista (spot) en España para los 15 años siguientes (2027-2041), con una banda baja y otra alta. M2 la usa para valorar el coste de la energía en el OPEX de un CPD. Las cifras de esta página salen de `reports/metricas/m3_precio.json`, que escribe `uv run python -m p3_planificacion_cpd.forecast`; los parámetros están en `config/forecast.yaml`.

## Objetivo

Dar a M2 un precio anual de la electricidad (EUR/MWh nominales) con tres escenarios, `bajo`, `central` y `alto`, que cubra vidas útiles largas. Un CPD consume energía de forma casi continua, así que el precio medio anual es lo que importa; la forma del mes a mes importa poco.

Salida (`data/gold/prevision_precio_electrico.parquet`): una fila por año natural de 2027 a 2041 con `anio`, `precio_central_eur_mwh`, `precio_bajo_eur_mwh` y `precio_alto_eur_mwh`. Se publica también `prevision_precio_electrico_mensual.parquet` (`fecha` y las mismas tres columnas, de enero de 2027 a diciembre de 2041).

!!! warning "Incertidumbre"
    Más allá de unos 2 años la previsión no es un pronóstico del modelo: es un nivel de largo plazo con una banda. Pasados 10 años la incertidumbre es muy alta y la banda es solo la dispersión histórica de los precios anuales. Se usan precios nominales, sin descontar inflación.

## Decisión del modelo

Se compararon seis alternativas con el mismo backtesting temporal (ver más abajo) y se eligió la reversión a la media en log-precio, con un nivel de largo plazo como ancla fuera del horizonte del modelo.

| Alternativa | ¿Elegida? | Motivo |
|---|---|---|
| Media histórica | No (referencia) | MAE h1-24 de 43,2 EUR/MWh frente a 43,0 del elegido: casi igual. No tiene estacionalidad ni memoria del último valor |
| Naïve (último valor) | No (referencia) | MAPE h1-24 de 77,9 %: el último mes dice poco del precio a 1-2 años en un mercado que vuelve a su nivel. Es la referencia del criterio |
| Naïve estacional (mismo mes del año anterior) | No (referencia) | El peor MAPE de las referencias (90,0 %): repite los picos de un año a otro, p. ej. el de 2022 |
| ETS / Holt-Winters (log, tendencia amortiguada) | No | Inestable: MAPE h1-24 de 110,1 % y MAE de 107,7 a 13-24 meses. Con 60-150 datos la tendencia amortiguada extrapola subidas y bajadas que no continúan |
| SARIMA(1,0,0)(1,0,0)12 con constante (log) | No (empate técnico) | MAE h1-24 de 43,1 frente a 43,0 del elegido y mejor MAE a 1-12 meses (34,5 frente a 35,7), pero peor MAPE (54,4 % frente a 50,6 %). Mismo comportamiento de reversión con más parámetros |
| **Reversión a la media (log, AR(1) + estacionalidad mensual)** | **Sí** | Menor MAE h1-24 entre los candidatos y menor MAPE de todos (50,6 %). Tiene un parámetro de persistencia (phi), un nivel y 12 efectos mensuales, es fácil de explicar y de anclar a un nivel de largo plazo |
| LSTM / otras redes | No | Con 155 observaciones mensuales no hay datos para entrenar una red sin sobreajustar, y no daría una banda interpretable a 15 años |
| Prophet | No | Ajusta una tendencia por tramos y estacionalidad aditiva; con un único episodio de crisis tomaría el nivel de 2022 como tendencia y la extrapolaría. Dependencia nueva sin ganancia esperada sobre la reversión. No se probó |

**Resultado honesto.** El elegido cumple el criterio del workflow (MAPE 50,6 % < 77,9 % del naïve), pero la ventaja sobre la media histórica es pequeña: a 1-12 meses la reversión reduce el MAE un 8 % (35,7 frente a 39,0), pero a 13-24 meses es peor que la media (50,8 frente a 47,6). El precio mayorista es muy poco predecible a este horizonte y ningún modelo lo resuelve; el valor del modelo está en la estacionalidad y en no extrapolar la tendencia.

**Crisis de 2022.** Rompe cualquier modelo ajustado antes: los modelos entrenados con datos hasta 2019-2021 se apoyaban en un precio de 34-60 EUR/MWh (medias anuales de 2014-2020) mientras la media de 2022 fue de 168. Se decidió:

- Evaluar de dos formas: **completa** (todos los meses) y **sin crisis** (se dejan de puntuar los meses de 2021 a 2023, aunque los modelos se entrenan con todo el pasado).
- El modelo se elige con la evaluación completa; la evaluación sin crisis es una comprobación de robustez. Los resultados coinciden: gana la reversión (MAPE 50,0 % frente a 86,0 % del naïve), con la media histórica casi igual en MAE.
- Descartada una **variable de régimen** (por ejemplo un indicador 0/1 para 2021-2023): hay un único episodio, así que no se puede estimar su efecto ni validarlo, y para el futuro no hay forma de saber cuándo vuelve un régimen.
- Excluir 2021-2023 del nivel de largo plazo y del índice estacional, porque son un cambio de nivel y no el comportamiento normal del mercado.

## Datos de entrada

- **Serie objetivo:** precio del mercado spot diario (`precios_diarios.parquet`, `tipo_precio` = «Precio mercado spot»), de REE, 2014-01-01 a 2026-11-28, en EUR/MWh nominales.
- **Agregación:** media mensual simple de los días. Desde 2025 el dato original viene en cuartos de hora y ya está agregado a día. Se conserva un mes si tiene al menos el 90 % de sus días: noviembre de 2026 (28 de 30 días) entra. Resultado: **155 meses**, de enero de 2014 a noviembre de 2026, sin huecos.
- **PVPC:** solo referencia descriptiva (desde junio de 2021). Es otra definición de precio, con peajes y cargos, así que no se mezcla con el spot: la media anual del PVPC es 287,1 EUR/MWh en 2022 frente a 167,7 del spot, y 136,6 frente a 65,5 en 2025.
- **Hecho en el almacén:** `hecho_precio_electrico_diario` contiene la misma serie; se lee del parquet de `data/bronze/ree/` porque la capa silver no tiene los precios.

## Entrenamiento o calibración

- **Transformación:** los modelos ETS, SARIMA y reversión trabajan sobre `log(precio)`: el precio es positivo, las oscilaciones son proporcionales al nivel y el pronóstico no puede ser negativo. Las previsiones se devuelven en EUR/MWh con `exp` (mediana, sin corrección de sesgo).
- **Partición:** backtesting de **origen rodante con ventana expansiva**. Primer origen: enero de 2019 (60 meses de entrenamiento); después uno cada 3 meses hasta octubre de 2025. En cada origen se ajusta con los meses **anteriores** al origen y se prevé hasta 24 meses; se compara con lo observado. Son **28 orígenes** y 650 pares previsión-observación por modelo (362 sin la crisis). Los orígenes se solapan, por lo que no son independientes.
- **Sin fuga:** la serie se corta con `serie.index < origen` antes de llamar al modelo, cada modelo es una función pura sin estado, los tests comprueban que cambiar lo posterior al origen no altera la previsión, y el nivel, el índice estacional y la desviación de la reversión se calculan solo con el entrenamiento de cada origen. No hay `Pipeline` de scikit-learn porque no se usa scikit-learn; la protección frente a fuga es la partición temporal y esas funciones puras.
- **Semilla:** 42 desde `config/forecast.yaml`. Ningún modelo es aleatorio, así que las ejecuciones repetidas dan el mismo resultado.

**Parámetros por modelo**

| Modelo | Parámetros |
|---|---|
| Media / naïve / naïve estacional | Sin parámetros |
| ETS | `ExponentialSmoothing` de statsmodels sobre log-precio: tendencia aditiva amortiguada, estacionalidad aditiva de 12 meses, inicialización `heuristic` (menos parámetros libres); suavizados y amortiguación estimados por el optimizador |
| SARIMA | (1,0,0)(1,0,0)₁₂ con constante, sobre log-precio. El PACF del log-precio se corta en el retardo 1 (0,79 y luego -0,22) y el ACF decae despacio, lo que apunta a un AR(1). El AIC sobre la primera ventana (hasta 2018) de 4 órdenes vecinos lo confirma: -34,4 frente a -33,2, -32,5 y -32,5. Sin búsqueda exhaustiva, y sin diferenciar (d = D = 0) porque el precio vuelve a un nivel |
| Reversión a la media | log p_t = μ + s_mes + x_t, con x_t = φ·x_{t-1} + ε_t. μ es la media del log-precio del entrenamiento, s_mes la desviación media de cada mes y φ se estima por mínimos cuadrados, recortado a 0,99. Con todos los datos: φ = 0,86 (la desviación se reduce a la mitad en unos 5 meses), σ = 0,27 |

**Previsión final (a 15 años).** Un SARIMA o una reversión sin ancla dan una constante estacional a partir del segundo año. Se hace explícito con un ancla:

1. **Nivel de largo plazo = 57,6 EUR/MWh**: media del precio desestacionalizado en 2015-2019 y en 2024-noviembre de 2026 (sin 2014, nivel de arranque, ni 2020-2023). Desestacionalizar evita que un año incompleto sesgue el nivel.
2. **Índice estacional** multiplicativo (media 1) con los años completos fuera de 2021-2023: mínimo en abril (0,66) y máximo en diciembre (1,20).
3. **Mezcla** en logaritmos: peso del modelo 1 en el mes de origen, bajando linealmente a 0 a los 24 meses; el resto converge a `nivel × índice estacional`. El año 2027 todavía lleva el precio alto de finales de 2026.
4. **Bandas** `bajo` y `alto` de un intervalo del 80 %: `central × exp(∓ z·σ)` con z = 1,28. σ (log de la media anual) es 0,28 en los años 1-2 (RMSE del backtesting sin crisis de la media de 12 meses: 0,28 a 1-12 meses y 0,16 a 13-24; 13 y 9 orígenes), crece linealmente hasta 0,46 en el año 10 y se queda constante. 0,46 es la desviación típica del log de las medias anuales de 2014-2025, que **incluye la crisis**. Se acota por esa dispersión porque, con la evaluación completa, el error del modelo a 13-24 meses (RMSE log 0,71) sería mayor que la dispersión histórica y contaría el mismo episodio dos veces.

Los parámetros de la previsión final (años de convergencia, intervalo, periodos del nivel, años de la crisis) están en `config/forecast.yaml` con su motivo.

**Métricas del backtesting** (EUR/MWh y %; menor es mejor; 28 orígenes, 24 meses de horizonte).

Evaluación completa:

| Modelo | MAE h1-12 | MAE h13-24 | MAE h1-24 | RMSE h1-24 | MAPE h1-12 | MAPE h13-24 | MAPE h1-24 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Media histórica | 39,0 | 47,6 | 43,2 | 65,6 | 51,3 % | 56,7 % | 53,9 % |
| Naïve | 40,0 | 68,9 | 53,9 | 77,6 | 58,3 % | 98,9 % | 77,9 % |
| Naïve estacional | 52,7 | 67,4 | 59,8 | 83,1 | 72,6 % | 108,6 % | 90,0 % |
| ETS | 51,7 | 107,7 | 78,8 | 186,4 | 64,1 % | 159,3 % | 110,1 % |
| SARIMA | 34,5 | 52,3 | 43,1 | 65,4 | 48,0 % | 61,2 % | 54,4 % |
| **Reversión a la media** | 35,7 | 50,8 | **43,0** | 67,5 | 44,1 % | 57,7 % | **50,6 %** |

Sin los meses de 2021-2023 (mismas previsiones, 362 observaciones por modelo):

| Modelo | MAE h1-12 | MAE h13-24 | MAE h1-24 | RMSE h1-24 | MAPE h1-12 | MAPE h13-24 | MAPE h1-24 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Media histórica | 17,6 | 25,5 | 21,3 | 29,7 | 55,6 % | 61,1 % | 58,2 % |
| Naïve | 23,5 | 41,1 | 31,8 | 47,5 | 64,4 % | 110,4 % | 86,0 % |
| Naïve estacional | 25,6 | 51,8 | 37,9 | 56,6 | 71,2 % | 145,7 % | 106,2 % |
| ETS | 20,5 | 60,8 | 39,4 | 124,4 | 52,8 % | 158,3 % | 102,3 % |
| SARIMA | 19,6 | 29,1 | 24,1 | 33,7 | 53,7 % | 64,9 % | 59,0 % |
| **Reversión a la media** | 17,0 | 25,9 | **21,2** | 31,3 | 44,4 % | 56,3 % | **50,0 %** |

**Criterio de aceptación:** MAPE del elegido < MAPE del naïve: 50,6 % < 77,9 % (evaluación completa, h1-24). Se cumple. Sin la crisis, la crisis ya no explica la diferencia: 50,0 % frente a 86,0 %.

## Resultados

![Serie mensual y previsión a 15 años con banda](../img/m3_serie_prevision.png)

Precio spot mensual observado, PVPC de referencia, previsión central y banda del 80 %. La franja amarilla es 2021-2023.

| Año | Bajo | Central | Alto |
|---:|---:|---:|---:|
| 2027 | 52,1 | 74,4 | 106,3 |
| 2028 | 40,9 | 58,4 | 83,4 |
| 2029 | 39,2 | 57,6 | 84,6 |
| 2031 | 37,0 | 57,6 | 89,7 |
| 2036 | 32,0 | 57,6 | 103,6 |
| 2041 | 32,0 | 57,6 | 103,6 |

EUR/MWh nominales. De 2029 en adelante el central es el nivel de largo plazo; el resto de años sigue el mismo patrón de apertura de la banda (tabla completa en el JSON y en el parquet).

- **2027:** el central (74,4) está por encima del nivel de largo plazo porque el modelo arrastra el precio alto de 2026 (de 104,7 en julio a 166,7 en octubre de 2026), que decae con φ = 0,86. A partir de 2029 converge al nivel de 57,6.
- **Banda:** a partir del año 10 cubre de 32 a 104 EUR/MWh. Para comparar, las medias anuales de 2014-2025 fueron de 34 a 168 EUR/MWh: la banda del 80 % no cubre un nuevo 2022 (168), que quedaría fuera del escenario alto.

![MAE del backtesting por horizonte](../img/m3_error_horizonte.png)

El error crece con el horizonte para todos los modelos salvo la media. La reversión y el SARIMA van casi a la par; ETS se dispara (a la derecha, el salto a 150 EUR/MWh a 22 meses lo provoca algún origen en el que la tendencia amortiguada extrapola). La media histórica gana en los horizontes largos, como es de esperar de un modelo sin memoria.

![Previsión a 24 meses desde enero de 2023](../img/m3_backtest_origen.png)

Ejemplo de un origen del backtesting (enero de 2023, justo después del pico): los modelos de reversión y SARIMA bajan al nivel histórico y se quedan cerca de lo observado en 2023, y fallan en 2024, cuando el precio cayó por debajo de 20. El naïve estacional repite el pico de 2022.

## Limitaciones

- **Poca capacidad predictiva.** Con un MAPE de 44 % a 65 % a 1-2 años (salvo ETS), el modelo no pronostica el precio con precisión; sirve para dar un nivel plausible y una banda, y los resultados de M2 deben leerse con el escenario bajo y alto, no solo con el central.
- **Crisis de 2022 y episodios de régimen.** Ningún modelo anticipa una crisis como la de 2021-2023. La banda del 80 % no la cubre en el largo plazo. Si el aumento de 2026 (de 16,4 EUR/MWh en febrero a 166,7 en octubre y 164,5 en noviembre, mes incompleto) se convirtiera en un nuevo régimen alto, la previsión central estaría muy por debajo.
- **Pocos datos.** 155 meses y un solo ciclo de crisis; los 28 orígenes del backtesting se solapan y los σ de los años 1-2 se estiman con 13 y 9 orígenes sin crisis, así que son ruidosos.
- **Regulación y mix.** La previsión no modela cambios regulatorios, la entrada de renovables y almacenamiento, ni los combustibles. El nivel de largo plazo es una referencia histórica, no un escenario de mercado.
- **Cambio de granularidad en 2025.** Desde 2025 el spot viene a cuartos de hora y se agrega a media diaria, y de ahí a mensual: la media mensual es comparable, pero la volatilidad intradía ya no está en la serie.
- **Precio nominal.** No se descuenta inflación; M2 debe descontar o indexar según su método.
- **Spot frente a factura.** El spot no incluye peajes, cargos ni los contratos a plazo (PPA) con los que un CPD compra su energía.
- **Más allá de 10 años** la incertidumbre es muy alta: el central es constante y la banda es la dispersión histórica.

## Decisiones relacionadas
Ver la [bitácora](../bitacora.md).
