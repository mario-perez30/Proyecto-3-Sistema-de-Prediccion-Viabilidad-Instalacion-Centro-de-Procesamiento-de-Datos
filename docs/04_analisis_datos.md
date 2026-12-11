> 🌐 **Castellano** · [English](en/04_analisis_datos.md) · [Català](ca/04_analisis_datos.md)

# 4. Informe de análisis de los datos

Análisis exploratorio de la demanda y el precio de la electricidad en España, y desarrollo y validación de los modelos predictivos. Las figuras y cifras se regeneran con `python scripts/informe_analisis.py` (resumen numérico en `docs/figuras/resumen_analisis.json`).

## 4.1 Calidad de los datos

Resultado del informe de validación del ETL (`data/processed/validacion_electricidad.json`), última ejecución el 23-11-2026:

| Tabla | Filas | Periodo | Duplicados | Huecos | Fuera de rango | Observaciones |
|---|---|---|---|---|---|---|
| Demanda diaria | 5.805 | 01-01-2011 → 22-11-2026 | 0 | 0 | 0 | Serie completa |
| Demanda mensual por CCAA | 2.520 | 01-2015 → 08-2026 | 0 | 0 | 0 (2 anulados) | Melilla sin datos en la API. Dos valores **negativos** de Cantabria (jul. y ago. 2026) son un error de la fuente: la limpieza los anula |
| Precio horario | 113.016 | 01-01-2014 → 22-11-2026 | 0 | 0 | 0 | El PVPC solo existe desde el 01-06-2021 (nueva tarifa 2.0TD): 64.991 horas anteriores sin PVPC |
| Temperatura diaria (AEMET) | 5.803 | 01-01-2011 → 20-11-2026 | 0 | 0 | — | 18 estaciones (17,7 con dato de media al día). AEMET publica con ~2 días de retraso; esos días se rellenan con la temperatura normal |

Incidencias encontradas y corregidas durante el desarrollo, todas con un test automático asociado:

1. La API **añade el día en curso** (provisional e incompleto) aunque se pida hasta ayer. Se recorta.
2. La API devuelve error 502 permanente para Melilla. El ETL avisa y continúa.
3. Demanda autonómica negativa en la fuente. Se anula en la limpieza y no se carga en el warehouse.
4. Desde octubre de 2025 el precio es cuartohorario. Se agrega a la hora.
5. AEMET limita las consultas a 6 meses y a unas pocas peticiones por minuto (error 429). El cliente trocea por semestres, pide las 18 estaciones en una sola consulta y espera más tras un 429. Si falta la previsión de una comunidad, los pesos de las demás se reescalan.

## 4.2 Demanda eléctrica

<!-- figura: inf-01-demanda-diaria | Demanda eléctrica nacional diaria -->
![Demanda eléctrica nacional diaria](figuras/01_demanda_diaria.png)

| Año | 2011 | 2013 | 2015 | 2017 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TWh | 270,0 | 260,6 | 262,8 | 267,9 | 264,7 | 250,1 | 256,5 | 250,5 | 246,7 | 249,0 | 256,3 |

- **Tendencia**: la demanda nacional es prácticamente plana desde 2011 (≈ 711 GWh/día de media), con una ligera bajada hasta 2023 por eficiencia energética y autoconsumo solar, que no pasa por la red. 2025 marca un repunte (+2,9 % sobre 2024), coherente con la electrificación y los nuevos consumos como los CPD.
- **Eventos**: el confinamiento de 2020 bajó la demanda anual un 5,5 %. El día de menor demanda de toda la serie es el **28-04-2025 (403 GWh)**, el día del apagón peninsular. El máximo es el 25-01-2011 (926 GWh), una ola de frío.

<!-- figura: inf-02-estacionalidad-demanda | Estacionalidad de la demanda -->
![Estacionalidad de la demanda](figuras/02_estacionalidad_demanda.png)

- **Estacionalidad anual doble**: máximos en invierno (calefacción) y verano (aire acondicionado) y mínimos en primavera y otoño.
- **Estacionalidad semanal**: el fin de semana la demanda cae un **13,2 %** respecto a los laborables. Por eso el calendario (fin de semana, festivos, puentes) es imprescindible en el modelo.

## 4.3 Precio de la electricidad

<!-- figura: inf-03-precio-diario | Precio del mercado diario -->
![Precio del mercado diario](figuras/03_precio_diario.png)

| Año | 2014 | 2016 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (hasta 19-11) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| €/MWh | 42,1 | 39,7 | 57,3 | 47,7 | 34,0 | 111,9 | 167,5 | 87,1 | 63,0 | 65,3 | 88,2 |

- **Tres regímenes**: estable entre 35 y 60 €/MWh (2014-2020); **crisis del gas** (2021-2023), con un máximo diario de **545 €/MWh el 08-03-2022**; y vuelta a niveles de 60-90 €/MWh con mucha más volatilidad desde 2024.
- **Precios cero y negativos**: 2.820 horas con precio ≤ 0 €/MWh, el 90 % desde 2024 (784, 797 y 950 horas en 2024, 2025 y 2026) por exceso de producción renovable. Antes solo hubo episodios aislados (177 horas en la primavera de 2014, muy eólica, y 112 en 2022-2023).
- 2026 muestra una subida fuerte en el segundo semestre (167 €/MWh de media en octubre).

<!-- figura: inf-04-perfil-horario-precio | Perfil horario del precio -->
![Perfil horario del precio](figuras/04_perfil_horario_precio.png)

El **perfil horario se ha invertido**. En 2018 la hora más cara era por la noche y la diferencia entre horas era pequeña. En 2026 el precio cae a unos 25 €/MWh entre las 12 y las 15 h (la "curva de pato" de la solar) y supera los 140 €/MWh a las 20-21 h. Para un CPD con consumo constante, esto implica que la **producción fotovoltaica propia** o un contrato a largo plazo (PPA) solar cubre justo las horas baratas, y que el riesgo de coste está en las horas nocturnas.

## 4.4 Correlación entre demanda y precio

<!-- figura: inf-05-correlacion-demanda-precio | Demanda frente a precio -->
![Demanda frente a precio](figuras/05_correlacion_demanda_precio.png)

| Periodo | Correlación de Pearson (demanda diaria, precio diario) |
|---|---|
| 2014-2020 | 0,42 |
| 2021-2023 (crisis) | 0,19 |
| 2024-hoy | 0,39 |

Existe una correlación positiva moderada: los días de más demanda necesitan centrales más caras (ciclos combinados de gas). Durante la crisis la relación casi desaparece, porque el precio lo dominaba el precio del gas y no la demanda. Conclusión para el modelo: la demanda explica solo una parte del precio, y las variables más determinantes (precio del gas, del CO₂, viento y sol) no están en los datos actuales. Es una **mejora identificada** para versiones futuras.

## 4.5 Distribución territorial

<!-- figura: inf-06-demanda-ccaa | Demanda por comunidad autónoma -->
![Demanda por comunidad autónoma](figuras/06_demanda_ccaa.png)

En 2025, **Cataluña (45,3 TWh), Andalucía (41,4 TWh), la Comunidad de Madrid (29,0 TWh) y la Comunitat Valenciana (27,8 TWh)** concentran el 56 % de la demanda. Son también las zonas con más CPD en España (Madrid y Barcelona, según PeeringDB). Para la viabilidad, la demanda autonómica sirve para medir el **peso relativo** de un CPD nuevo sobre la red regional: un CPD de 50 MW pesa mucho más en La Rioja (1,5 TWh) que en Cataluña.

## 4.6 Demanda horaria y potencia punta

La red eléctrica no se dimensiona para la energía diaria sino para la **punta**: la hora de máxima demanda. Para saber si hay "disponibilidad energética" para un CPD hay que mirar la punta. Desde 2019 REE publica la demanda peninsular cada 5 minutos: 68.969 horas.

| Tabla | Filas | Periodo | Huecos | Observaciones |
|---|---|---|---|---|
| Demanda horaria peninsular | 68.969 | 01-01-2019 → 22-11-2026 | 223 horas | Unos 11 días en los que la fuente no tiene lecturas de 03:00 a 21:00 (comprobado pidiéndolos uno a uno). No se inventan: la vista `vw_punta_diaria` cuenta las horas de cada día y el modelo interpola esos días. El apagón del 28-04-2025 (mínimo de unos 2.100 MW) se conserva porque es un dato real |

<!-- figura: inf-11-punta-perfil-y-estaciones | Curva diaria y punta por estación -->
![Curva diaria y punta por estación](figuras/11_punta_perfil_y_estaciones.png)

- **La forma del día cambia con la estación.** En invierno la punta es a las **20 h** (iluminación y calefacción al volver a casa). En verano es a las **14 h**, con una meseta de 41-42 GW entre las 12 y las 18 h (aire acondicionado). En primavera la curva es mucho más baja.
- **La punta de verano ya supera a la de invierno.** Hasta 2025 el máximo anual solía ser invernal (récord de 44.153 MW en 2021). En 2026 el verano marcó **45.772 MW el 23-07-2026 a las 14 h**, y las cinco puntas más altas de la serie son de julio y septiembre de 2026, todas a las 14 h.
- **Consecuencia para un CPD**: su consumo de refrigeración es máximo justo en las horas punta de verano. A cambio, esas mismas horas de mediodía son las de precio más bajo gracias a la solar (sección 4.3), así que la fotovoltaica propia reduce a la vez el coste y el peso sobre la punta.

## 4.7 Modelos predictivos

### Ingeniería de variables

Aplicando las técnicas de la sesión de *Advanced Feature Engineering*, el modelo de corto plazo usa estas variables, todas calculadas solo con información disponible antes del día a predecir:

| Grupo | Variables | Por qué |
|---|---|---|
| Calendario | Día de la semana, mes, día del año, fin de semana, agosto, Navidad | La demanda cae un ~15-20 % el fin de semana y en agosto |
| Festivos | Festivo nacional y **puente** (laborable entre festivo y fin de semana) | Conocimiento del dominio: un puente se comporta casi como un festivo |
| Estacionalidad | 3 pares seno/coseno de periodo anual (Fourier) | Describen de forma suave el ciclo invierno-primavera-verano |
| Retardos (lags) | Valor de hace 1, 2, 7, 14 y 364 días (precio: también 28) | Lo más informativo: cómo fue el pasado reciente y el mismo día del año anterior |
| Ventanas móviles | Media, desviación, mínimo y máximo de 7 y 28 días (precio: también 90) | Nivel y volatilidad recientes, suavizando el ruido |
| Diferencias | Variación respecto a la semana anterior | Captura la tendencia de corto plazo |
| Eventos | Confinamiento, crisis del gas, excepción ibérica, apagón | Periodos anómalos que el modelo no puede deducir solo |
| **Temperatura** (consumo y punta) | Temperatura media, máxima y mínima; grados-día de frío (base 15 °C) y de calor (base 21 °C); media de grados-día de los últimos 3 días; máxima del día anterior | La demanda tiene forma de U frente a la temperatura (ver 4.7). La media de 3 días recoge la **inercia térmica** de los edificios en las olas de calor |

Las ventanas se calculan sobre la serie desplazada un día para evitar la **fuga de información** (*data leakage*): un test automático comprueba que la variable del día *t* nunca usa el valor de *t*.

Para la demanda se modela el **logaritmo**, que estabiliza la varianza y convierte los errores en relativos. Para el precio diario no se puede usar, porque desde 2024 hay días a 0 €/MWh y horas negativas.

### Modelos

| Horizonte | Modelo | Detalle |
|---|---|---|
| Corto plazo (días) | `HistGradientBoostingRegressor` (scikit-learn) | 600 árboles, tasa de aprendizaje 0,05, 31 hojas, regularización L2. **Predicción recursiva**: cada día predicho alimenta los retardos del siguiente. |
| Largo plazo del consumo (meses, 10 años) | Holt-Winters (statsmodels) | Nivel + tendencia **amortiguada** + estacionalidad anual sobre el logaritmo. La amortiguación evita extrapolar en línea recta durante 10 años. |
| Largo plazo del precio (meses, 10 años) | AR(1) con constante sobre el logaritmo (SARIMAX de statsmodels) | **Reversión a la media**: tras un periodo extremo, la previsión vuelve gradualmente a la media histórica y el intervalo queda acotado. |
| Referencias | Ingenuo semanal (mismo día de la semana anterior), ingenuo anual (mismo día del año anterior) e ingenuo mensual (mismo mes del año anterior) | Un modelo solo es útil si los mejora. |

### Validación

Se usa **validación con origen móvil** (*walk-forward*), que respeta el orden temporal:

- **Corto plazo**: 12 cortes consecutivos. En cada uno se entrena con todo el histórico anterior y se predicen recursivamente los 30 días siguientes, lo que cubre el último año completo.
- **Largo plazo**: 3 cortes separados 6 meses, prediciendo 24 meses en cada uno.

Métricas: MAE, RMSE, MAPE (solo con valores lejos de cero), R² y **MASE**, que es el MAE dividido por el del modelo ingenuo semanal en todo el histórico: un valor por debajo de 1 indica que el modelo lo mejora.

**Intervalos de confianza.** En el corto plazo, el intervalo del 90 % se calibra con los cuantiles 5 % y 95 % del error real del backtesting en cada paso del horizonte (día 1, día 2…). Así refleja lo que el modelo se equivoca de verdad y se abre con el horizonte. En el largo plazo, para el consumo se simulan 1.000 trayectorias del modelo Holt-Winters; para el precio se usa el intervalo analítico del modelo AR(1).

### Resultados: consumo

**Temperatura.** El análisis de errores del primer modelo mostró que fallaba sobre todo en verano: un 5,6 % de MAPE en septiembre frente a un 1,9 % en octubre, con los peores días del 4 al 8 de septiembre de 2026, una ola de calor. Por eso se añadió la temperatura de AEMET: una estación por comunidad autónoma, ponderada por la demanda eléctrica de cada comunidad.

<!-- figura: inf-10-temperatura-demanda | Temperatura y demanda -->
![Temperatura y demanda](figuras/10_temperatura_demanda.png)

La demanda laborable tiene **forma de U** frente a la temperatura media ponderada: es mínima hacia los **18 °C (658 GWh/día)** y sube con el frío (calefacción) y, más todavía, con el calor (aire acondicionado): **817 GWh/día a 28 °C, un 24 % más**.

Para predecir hace falta la temperatura **futura**, que no se conoce. Se comparan cuatro formas de usarla:

| Modelo | Temperatura en los días a predecir | MAPE días 1-7 | MAPE días 8-30 |
|---|---|---|---|
| Sin temperatura | — | 2,51 % | 3,99 % |
| Temperatura normal | La media histórica de esa fecha (climatología) | 2,99 % | 3,44 % |
| **Previsión a 7 días (elegido)** | **La previsión de AEMET los 7 primeros días y la normal después** | **1,82 %** | **3,28 %** |
| Temperatura real | La observada (solo como máximo teórico; en la práctica no se conoce) | 1,82 % | 2,47 % |

En el backtesting, la "previsión" de los 7 primeros días es la temperatura observada. Es una aproximación optimista, porque los errores de la previsión de AEMET a 1-3 días son de 1-2 °C. En producción se usa la previsión real, que el ETL descarga cada día (`prevision_temperatura.parquet`). Usar la temperatura normal desde el primer día empeora los días 1-7: cuando hace un tiempo anormal, la temperatura normal engaña al modelo más que no usar ninguna.

**Corto plazo** (12 cortes de 30 días, del 28-11-2025 al 22-11-2026, 360 días predichos):

| Modelo | MAE (MWh/día) | RMSE (MWh/día) | MAPE | MASE |
|---|---|---|---|---|
| **Gradient boosting con temperatura (previsión 7 días)** | **21.395** | **28.265** | **2,94 %** | **0,71** |
| Gradient boosting sin temperatura | 26.623 | 33.949 | 3,65 % | 0,88 |
| Gradient boosting con temperatura normal | 24.182 | 30.505 | 3,34 % | 0,80 |
| Gradient boosting con temperatura real (máximo teórico) | 16.490 | 21.147 | 2,32 % | 0,55 |
| Ingenuo semanal | 41.252 | 56.690 | 5,69 % | 1,37 |
| Ingenuo anual | 35.762 | 49.544 | 4,89 % | 1,18 |

Con la temperatura, el modelo **reduce el error un 19 %** respecto al mismo modelo sin ella, un 48 % respecto al ingenuo semanal y un 40 % respecto al ingenuo anual. Hasta el 2,32 % de la previsión perfecta queda margen, que se podría aprovechar con previsiones meteorológicas a más de 7 días.

<!-- figura: inf-07-backtesting-consumo | Backtesting del consumo -->
![Backtesting del consumo](figuras/07_backtesting_consumo.png)

**Largo plazo** (3 cortes de 24 meses):

| Modelo | MAE (MWh/mes) | MAPE | MASE |
|---|---|---|---|
| **Holt-Winters amortiguado** | **610.594** | **2,78 %** | **0,89** |
| Ingenuo anual | 722.125 | 3,32 % | 1,05 |

<!-- figura: inf-08-prevision-consumo | Previsión del consumo a 10 años -->
![Previsión del consumo a 10 años](figuras/08_prevision_consumo.png)

**Previsión**: la demanda nacional se estabiliza en torno a **265 TWh/año** (escenario central), con un intervalo del 90 % que se abre de 245-285 TWh en 2027 a 213-330 TWh en 2035. El modelo estadístico no incorpora cambios estructurales futuros (vehículo eléctrico, bombas de calor, hidrógeno, nuevos CPD), que empujarían la demanda hacia la parte alta del intervalo. Por eso el simulador permite añadir el consumo de un CPD concreto sobre esta base (`consumo.anadir_cpd`).

### Resultados: potencia punta

Objetivo: la **punta horaria** de cada día (la mayor de las 24 medias horarias, en MW), la misma definición que usa la previsión oficial de REE. Se usan los modelos genéricos con temperatura y, a largo plazo, la punta máxima de cada mes.

**Corto plazo** (12 cortes de 30 días):

| Modelo | MAPE días 1-7 | MAPE días 8-30 | MAPE total | MAE (MW) |
|---|---|---|---|---|
| **Temperatura los días 1-7 y sin ella después (elegido)** | **2,78 %** | **5,92 %** | **5,19 %** | **1.978** |
| Sin temperatura | 3,90 % | 5,92 % | 5,45 % | 2.078 |
| Temperatura prevista 7 días y normal después | 2,78 % | 6,87 % | 5,91 % | 2.253 |
| Temperatura real (máximo teórico) | 2,78 % | 4,96 % | 4,45 % | 1.668 |
| Ingenuo semanal | 4,04 % | 6,26 % | 5,74 % | 2.115 |
| Ingenuo anual | 8,00 % | 7,39 % | 7,53 % | 2.863 |

A diferencia de la energía diaria, en la punta **usar la temperatura normal a partir del día 8 empeora el modelo**. La punta depende tanto del calor que, en un verano anómalo como el de 2026, suponer un tiempo normal la infravalora (sesgo del −4,8 %; los peores errores son la ola de calor de septiembre). Se probó a mantener durante unos días la anomalía de temperatura de la última semana, pero mejoraba poco la punta y empeoraba el consumo. La solución elegida es un **modelo por horizonte** (`ModeloPorHorizonte`): el modelo con temperatura los 7 primeros días y el modelo sin temperatura después, que conserva en sus retardos si el periodo está siendo anómalo.

<!-- figura: inf-07-backtesting-punta | Backtesting de la punta -->
![Backtesting de la punta](figuras/07_backtesting_punta.png)

**Comparación a 1 día con la previsión oficial de REE** (últimos 60 días):

| Previsión | MAE (MW) | MAPE |
|---|---|---|
| Previsión oficial de REE | 265 | 0,78 % |
| Modelo propio (con la temperatura del día) | 700 | 2,04 % |

A 1 día, la previsión de REE es claramente mejor: usa información que no es pública, como la previsión meteorológica horaria o la demanda en tiempo real. El modelo propio no compite en ese horizonte. Su valor está en los horizontes que REE no publica (30 días y 10 años), que son los que importan para decidir la ubicación de un CPD.

**Largo plazo** (3 cortes de 24 meses): Holt-Winters MAPE 5,18 % frente a 5,55 % del ingenuo anual.

<!-- figura: inf-08-prevision-punta | Previsión de la punta a 10 años -->
![Previsión de la punta a 10 años](figuras/08_prevision_punta.png)

La previsión sitúa la punta anual en unos **47 GW** desde 2027, con un intervalo del 90 % que se abre hasta 35-64 GW en 2035. Hay que tomarla con cautela: con solo 7 años de historia, el modelo extrapola el salto de 2026. Si ese salto es estructural (calor más frecuente, electrificación, nuevos CPD), se marcarían récords cada verano; si fue un año excepcional, la punta volverá a 41-44 GW.

### Resultados: precio

**Corto plazo** (12 cortes de 30 días):

| Modelo | MAE (€/MWh) | RMSE (€/MWh) | R² | MASE |
|---|---|---|---|---|
| **Gradient boosting** | **29,0** | **37,5** | **0,53** | 1,83 |
| Ingenuo semanal | 30,7 | 42,3 | 0,40 | 1,93 |
| Ingenuo anual | 52,3 | 65,9 | -0,46 | 3,29 |

El gradient boosting mejora a los dos modelos de referencia, sobre todo en RMSE (-11 %), es decir, en los errores grandes. La mejora es mucho menor que en la demanda: el precio diario depende del viento, del sol y del gas, que el modelo no conoce. El MASE es mayor que 1 porque el último año ha sido mucho más volátil que la media histórica con la que se calcula la escala, y en ese año los modelos de referencia también fallan más.

<!-- figura: inf-07-backtesting-precio | Backtesting del precio -->
![Backtesting del precio](figuras/07_backtesting_precio.png)

**Largo plazo** (3 cortes de 24 meses):

| Modelo | MAE (€/MWh) | RMSE (€/MWh) |
|---|---|---|
| Reversión a la media AR(1) (elegido) | 31,6 | 40,2 |
| Holt-Winters amortiguado (descartado) | 35,7 | 44,7 |
| Ingenuo anual | 29,0 | 35,5 |

Ningún modelo estadístico predice bien el precio a 24 meses: los periodos de validación (2023-2026) incluyen la salida de la crisis del gas y la subida de 2026. Se descartó Holt-Winters porque, además de ser peor, su intervalo a 10 años iba de 3 a más de 7.000 €/MWh. Se elige el modelo de **reversión a la media**, que tiene sentido económico (los precios extremos tienden a volver a su media) y da un intervalo acotado. Aunque el ingenuo anual tiene menos error a 24 meses, no sirve a 10 años: repetiría indefinidamente el último año.

<!-- figura: inf-08-prevision-precio | Previsión del precio a 10 años -->
![Previsión del precio a 10 años](figuras/08_prevision_precio.png)

| Año | 2027 | 2028 | 2029 | 2030-2036 |
|---|---|---|---|---|
| Central (€/MWh) | 82,2 | 62,3 | 59,9 | 59,5 |
| Intervalo 90 % | 34-198 | 24-160 | 23-154 | 23-153 |

## 4.8 Aplicación al CPD: coste energético y peso en la punta

Escenario de ejemplo: CPD de **50 MW de potencia TI**, PUE 1,3 y factor de carga del 75 %.

- Consumo: 50 × 0,75 × 1,3 × 8.760 h = **427 GWh/año**, el **0,16 %** de la demanda nacional prevista.
- Coste de la energía (solo precio de mercado, sin peajes ni cargos):

| Año | Optimista | Central | Pesimista |
|---|---|---|---|
| 2027 | 14,6 M€ | **35,1 M€** | 84,4 M€ |
| 2028 | 10,4 M€ | **26,7 M€** | 68,6 M€ |
| 2030 en adelante | 9,9 M€ | **25,4 M€** | 65,3 M€ |

<!-- figura: inf-09-coste-cpd-ejemplo | Coste anual de la energía del CPD -->
![Coste anual de la energía del CPD](figuras/09_coste_cpd_ejemplo.png)

**Peso en la punta.** En la hora punta hay que suponer el CPD a plena potencia: 50 MW × 1,3 = **65 MW**, un **0,14 %** de la punta prevista de 47 GW (`punta.peso_en_punta`). A nivel nacional es poco, pero las redes de distribución y los nudos de conexión tienen capacidades de decenas o centenares de MW. Por eso la disponibilidad real se decidirá por la capacidad de acceso del nudo cercano a cada municipio, que se integrará en la puntuación de viabilidad.

La amplitud entre escenarios (de 10 a 65 M€ al año) muestra que **el precio de la energía es el principal riesgo económico** del CPD. Recomendaciones que se derivan del análisis:

1. Asegurar parte del suministro con **contratos a largo plazo (PPA)** para reducir la exposición al escenario pesimista.
2. Instalar **fotovoltaica propia**: cubre las horas de mediodía, que ya son las más baratas, así que su valor está en la reducción de consumo de red más que en el arbitraje de precio.
3. Mejorar el **PUE**: pasar de 1,3 a 1,2 ahorra un 7,7 % de la factura (unos 2 M€/año en el escenario central).

## 4.9 Puntuación de viabilidad por municipio

### Datos territoriales

| Tabla | Fuente | Contenido |
|---|---|---|
| Municipios | INE (relación 2026 y padrón 2025 y 2015) + Eurostat GISCO (LAU 2024) | 8.132 municipios y 49.114.494 habitantes; población, crecimiento a 10 años, superficie, densidad y centroide. Todos con coordenadas dentro de España; 15 sin población de 2015 porque se crearon después |
| Clima municipal | AEMET, datos diarios 2023-2025 de todas las estaciones | 831 estaciones válidas (≥ 80 % de días) de 926. Cada municipio recibe la más cercana: 12 km de media, 41 km como máximo. Ejemplos: Córdoba tiene 84 días al año ≥ 35 °C y 841 grados-día; Lugo, 5 días y 83 grados-día |
| Transporte | OpenStreetMap + OurAirports | 9.968 salidas de autovía y 42 aeropuertos. Mediana de los 8.132 municipios: 9,1 km a la salida y 55,2 km al aeropuerto; entre los candidatos, 2,9 km y 32 km |
| CPD existentes | PeeringDB | 69 CPD con coordenadas (21 en Madrid capital, 6 en Barcelona…), usados solo para **validar** |
| Conectividad, red eléctrica, relieve, sismicidad, agua y datos por comunidad | SETID, PeeringDB, OpenStreetMap, Copernicus, BOE, WRI Aqueduct, REE, INE y MIVAU | Variables nuevas de cada dimensión (tabla siguiente y secciones 4.11 a 4.13); origen en el [informe 2](02_origen_datos.md) |

### Método: análisis multicriterio

1. Para cada municipio se calculan las variables según el CPD que se quiere instalar (por defecto, 50 MW TI, PUE 1,3 y carga del 75 %).
2. **Exclusiones**: municipios con menos de 5.000 habitantes (sin suelo industrial, servicios ni accesos para un CPD grande) o con menos de 100.000 habitantes a 50 km (sin personal técnico). Son dos filtros distintos y los dos se pueden cambiar en el dashboard (a 0 se desactivan); el motivo de exclusión dice cuál no se cumple. Opcionalmente, islas, Ceuta y Melilla. Quedan **1.293 candidatos**.
   **Datos ausentes**: una variable sin dato no excluye el municipio, sino que puntúa con la **nota neutra de 50** (el centro de la escala, ni premia ni penaliza), y la columna `variables_sin_dato` lo registra. Afecta a 16 municipios: 15 creados hace menos de 10 años, sin crecimiento de población, y Melilla, cuya demanda no publica REE. Antes quedaban excluidos por «datos incompletos»; ahora solo se excluye si falta la población, sin la que no se pueden aplicar los filtros.
   Si se elige una **zona** (comunidades o provincias), también se excluyen los municipios de fuera.
3. Cada variable se normaliza de 0 a 100 entre los candidatos (min-max recortado a los percentiles 2 y 98), salvo las que tienen una **escala absoluta** `(mejor, peor)`: las del agua y el consumo del CPD sobre la demanda de su comunidad, que tienen significado físico, se puntúan contra esos dos extremos fijos y no contra el resto de candidatos (sección 4.11). En el consumo la escala va de 0 % (nota 100) a un 25 % o más de la demanda regional (nota 0); así la nota cambia con la potencia del CPD, cosa que el min-max impedía. Con una zona elegida, la escala se calcula solo dentro de ella: la nota responde a "¿cuál es el mejor municipio de esta zona?" y **no se puede comparar con la de otra zona**.
4. Las variables se agregan en dimensiones y las dimensiones, con sus pesos, en la puntuación global. Las dimensiones sin datos se excluyen y se reescalan las demás.

| Dimensión | Variables (peso interno) | Peso |
|---|---|---|
| Clima | Grados-día de refrigeración (50 %), días ≥ 35 °C (30 %), máxima absoluta (20 %) | 20 % |
| Energía | Consumo del CPD sobre la demanda de su comunidad, con escala absoluta 0-25 % (24 %), sistema peninsular (16 %), distancia a subestación de 220 kV (25 %) y de 400 kV (15 %), ambas en escala logarítmica, y % renovable de la comunidad (20 %) | 10 % |
| Conectividad | Distancia al punto neutro, en escala logarítmica (50 %); cobertura de 1 Gbps (30 %); cobertura de fibra FTTH (20 %) | 20 % |
| Talento | Población a 50 km, en escala logarítmica (58 %); crecimiento a 10 años (25 %); % con estudios superiores de la comunidad (17 %) | 25 % |
| Transporte | Distancia a la salida de autovía, en escala logarítmica (52 %); al aeropuerto con vuelos regulares (35 %); al puerto, en escala logarítmica (13 %) | 15 % |
| Suelo | Cercanía a una densidad periurbana de 1.000 hab/km² (40 %); % de terreno llano (30 %); sismicidad NCSR-02 (20 %); % de suelo industrial (10 %) | 5 % |
| Agua | Estrés hídrico actual (35 %) y a 2050 (15 %), riesgo de sequía (30 %), variabilidad interanual (10 %) y estacional (10 %), WRI Aqueduct; los cinco con escala absoluta (sección 4.11) | 5 % |

Los pesos entre dimensiones son los de Mario y no cambian: las variables de Arnau entran **como criterios dentro de sus dimensiones** (`CRITERIOS` en `src/cpd/viabilidad.py`). En energía y suelo, las variables de Mario conservan su proporción y pasan a pesar el 40 % de la dimensión. Si una tabla territorial aún no se ha generado, sus criterios se ignoran y la dimensión se calcula con el resto; si una dimensión entera no tiene datos, se excluye y se reescalan las demás.

Con todas las tablas generadas (clima de AEMET incluido) no queda ninguna dimensión pendiente, así que el **peso efectivo coincide con el nominal**: clima 20 %, energía 10 %, conectividad 20 %, talento 25 %, transporte 15 %, suelo 5 % y agua 5 % (`models/viabilidad/resumen.json`).

### Accesibilidad por transporte

No es un modelo predictivo: son dos distancias medidas que entran en la puntuación como una dimensión más.

- **Carretera (60 %)**: la obra, los equipos pesados, los repuestos y los técnicos llegan por carretera. Se mide la distancia a la **salida** y no a la vía, porque una autovía que cruza un municipio sin salida no le da acceso. La escala es logarítmica: pasar de 1 a 5 km importa más que pasar de 40 a 44 km.
- **Aeropuerto (40 %)**: facilita la llegada de personal especializado y clientes.

Limitaciones:

- Las distancias son **en línea recta** desde el **centroide** del municipio: no son kilómetros por carretera ni tiempo de viaje. En municipios muy extensos, el centroide puede quedar lejos del casco urbano y de sus accesos.
- En las islas, Ceuta y Melilla, el punto más cercano puede estar al otro lado del mar (Melilla, a 162 km de una salida).
- Solo cuentan los enlaces etiquetados como `motorway_junction` en OpenStreetMap; puede faltar alguno.
- No se incluye el ferrocarril. El puerto más cercano entra con un 13 % de la dimensión (sección 4.11).

### Validación con los CPD existentes

Si la puntuación tiene sentido, los municipios donde el mercado ya ha construido CPD deberían salir bien puntuados. Cada uno de los 69 CPD de PeeringDB se asigna al municipio candidato más cercano y se mira su percentil. Los CPD a más de 25 km de cualquier candidato no cuentan; con toda España cuentan los 69:

| Versión | Percentil mediano | En el 25 % superior | En el 10 % superior | Comentario |
|---|---|---|---|---|
| Primera | 24 | 0 % | — | Premiaba pueblos de montaña remotos: Capileira, en Sierra Nevada, salía 2.º |
| Segunda, sin transporte | 77,4 | 52,2 % | 5,8 % | Cambios explicados más abajo |
| Con transporte (peso 0,10), sin tocar el resto de pesos | 80,3 | 55,1 % | 17,4 % | Efecto de añadir solo el transporte |
| **Actual: transporte al 15 % y pesos revisados** | **81,3** | **59,4 %** | **21,7 %** | Clima, energía y talento bajan 5 puntos cada uno para que los pesos sumen el 100 % |

Los cambios entre la primera versión y la segunda tienen sentido por sí mismos, no solo porque mejoren el resultado:

- el mínimo de 5.000 habitantes por municipio;
- más peso al talento, que mide la cercanía a un área metropolitana (personal, clientes y fibra);
- el suelo valora una densidad **periurbana** (polígonos industriales) y no "cuanto menos denso, mejor";
- menos peso a la energía, que apenas distingue entre municipios peninsulares;
- la escala se calcula solo entre candidatos.

**Cómo leer esta mejora.** Los pesos actuales se eligieron comparando siete combinaciones con transporte sobre **los mismos 69 CPD** con los que se valida, así que no es una prueba independiente: las cifras pueden ser optimistas. Además, los 69 CPD se reparten en solo 37 municipios, y los que comparten municipio cuentan varias veces. No se eligió la combinación con el percentil mediano más alto (84,1), porque dejaba la energía en solo un 5 %. Los pesos se presentan como configurables, no como verdad.

**Dentro de una zona, la validación puede ser más débil.** Al elegir solo la Comunidad de Madrid (31 CPD), el percentil mediano baja a 57,8 y solo el 35,5 % está en el 25 % superior: la puntuación distingue peor entre municipios de una misma área metropolitana. Ahí pueden pesar factores que la puntuación no recoge, como el suelo realmente disponible y la capacidad de la red en los nudos. En Cataluña (12 CPD) el percentil es 81,5 y en Andalucía (4 CPD), 80,3, pero son muy pocos casos para sacar conclusiones.

<!-- figura: inf-12-mapa-viabilidad | Mapa de viabilidad -->
![Mapa de viabilidad](figuras/12_mapa_viabilidad.png)

### Resultado tras la integración (CPD de 50 MW, las siete dimensiones)

Con las siete dimensiones, las variables nuevas, la nota de agua con escala absoluta (sección 4.11) y el análisis de estabilidad (`python -m cpd puntuar`, `models/viabilidad/puntuacion_municipios.csv`):

| Puesto | Municipio | Provincia | Puntuación | Clima | Conectividad | Agua | Prob. top 10 |
|---|---|---|---|---|---|---|---|
| 1 | **Tres Cantos** | Madrid | 82,1 | 65,4 | 97,2 | 34,2 | 99 % |
| 2 | Abrera | Barcelona | 79,3 | 82,5 | 89,6 | 58,7 | 92 % |
| 3 | Sant Adrià de Besòs | Barcelona | 79,1 | 68,0 | 99,1 | 48,8 | 95 % |
| 4 | El Prat de Llobregat | Barcelona | 78,8 | 68,5 | 99,4 | 58,7 | 85,2 % |
| 5 | Sant Boi de Llobregat | Barcelona | 78,6 | 68,5 | 99,3 | 58,7 | 85,8 % |
| 6 | Cornellà de Llobregat | Barcelona | 78,5 | 68,5 | 99,9 | 58,7 | 85 % |
| 7 | L'Hospitalet de Llobregat | Barcelona | 78,4 | 63,3 | 100,0 | 58,7 | 84 % |
| 8 | Colmenar Viejo | Madrid | 77,9 | 65,8 | 91,6 | 34,2 | 56,4 % |
| 9 | Sant Joan Despí | Barcelona | 77,6 | 61,7 | 99,2 | 58,7 | 48,4 % |
| 9 | Viladecans | Barcelona | 77,6 | 68,5 | 97,1 | 40,2 | 46,4 % |

**Validación con los 69 CPD de PeeringDB** (`models/viabilidad/resumen.json`): contados por CPD, el percentil mediano era **91,0** (antes 81,3), con un **75,4 %** en el 25 % superior. Desde el 03-12-2026 se cuenta **cada municipio una vez** (37 municipios), porque por CPD Madrid pesaba tantas veces como CPD tiene: percentil mediano **88,7**, **64,9 %** en el 25 % superior y **48,6 %** en el 10 % superior. La validación con intervalo y referencia de población está en la sección 4.15. La conectividad (distancia al punto neutro y fibra) es la que más acerca la puntuación a los CPD reales: los municipios del Llobregat, junto al punto neutro de Barcelona, suben a los primeros puestos. **No es una validación independiente**: los pesos entre dimensiones se eligieron con estos mismos CPD y los pesos internos de las variables nuevas son de criterio propio; la validación independiente es la de la sección 4.13.

Otros municipios: Colmenar Viejo 8.º, Guadarrama 12.º, Barcelona 35.ª, Alcobendas 46.º, Madrid 90.ª y Sevilla 836.ª. El agua penaliza al centro peninsular (Madrid y Tres Cantos, 34,2 sobre 100), pero ya no lo hunde a 0 y solo pesa un 5 %.

#### Estabilidad del ranking ante los pesos

Los pesos entre dimensiones son una elección, no una verdad, así que se mide cuánto se mueve el ranking si cambian. `src/cpd/estabilidad.py` sortea **500 combinaciones de pesos** alrededor de los oficiales (distribución de Dirichlet con concentración 40: un peso del 20 % varía unos ±6 puntos en una desviación típica) y recalcula el puesto de cada candidato. Salidas: `models/viabilidad/estabilidad_ranking.csv` (percentiles 5, 50 y 95 del puesto, probabilidad de top 10 y de top 50) y la clave `estabilidad_ranking` de `resumen.json`. El dashboard mostró estas dos columnas (**«Puestos si cambian los pesos»**, P5-P95, y **«Prob. top 10»**) hasta la decisión I22, que fijó los pesos; el análisis sigue aquí y en la línea de comandos.

- **8 de los 10 primeros** siguen en el top 10 en más de la mitad de las combinaciones; la probabilidad media de top 10 de los 10 oficiales es del 77,7 %.
- **Tres Cantos** es el más robusto: top 10 en el 99 % de las combinaciones (puesto entre 1 y 3 en P5-P95).
- El **Llobregat** es sólido (84-95 %); Colmenar Viejo, Sant Joan Despí y Viladecans están en el borde (46-56 %).
- La **amplitud** P5-P95 mediana de los 50 primeros es de 42 puestos: el top 50 es un grupo de buenos candidatos, no un orden fijo. Guadarrama, 12.º, puede ir del 2.º al 75.º (top 10 en el 33 %).

La lectura prudente es citar **grupos** (norte de Madrid y Llobregat) y no un único «mejor» municipio.

### Resultado de la versión anterior a la integración (referencia)

Versión de Mario, **sin conectividad, agua ni las variables nuevas**; se conserva para comparar.

| Puesto | Municipio | Provincia | Puntuación |
|---|---|---|---|
| 1 | **Tres Cantos** | Madrid | 87,0 |
| 2 | Guadarrama | Madrid | 85,4 |
| 3 | Abrera | Barcelona | 84,6 |
| 4 | Vacarisses | Barcelona | 84,5 |
| 5 | Colmenar Viejo | Madrid | 83,9 |
| 6 | Sant Pol de Mar | Barcelona | 83,0 |
| 7 | Viladecavalls | Barcelona | 82,9 |
| 8 | Becerril de la Sierra | Madrid | 82,3 |
| 8 | Esparreguera | Barcelona | 82,3 |
| 10 | Sant Vicenç de Montalt | Barcelona | 82,0 |

Los mejores municipios están en el **norte de Madrid** y en el **entorno de Barcelona**. El transporte y los nuevos pesos cambian el orden. **Tres Cantos**, uno de los polos reales de CPD de Madrid, pasa del puesto 10.º al 1.º: está a 0,2 km de una salida de autovía y a 18 km de Barajas. Algunos municipios de la sierra bajan: Becerril de la Sierra (a 10,3 km de una salida) pasa del 1.º al 8.º, y Cercedilla, del 3.º al 47.º. Las grandes ciudades tienen buen transporte, pero siguen lejos de los primeros puestos: Barcelona, 175.ª; Madrid capital, 242.ª; y Sevilla, 935.ª, con una nota de clima de 0,6 sobre 100.

**Cambio tras la integración:** la **conectividad** (puntos neutros, fibra y latencia con los clientes) entra ya con un 20 % de peso y el **agua** con un 5 %, sin cambiar los pesos entre dimensiones. Como se esperaba, mejora la posición de los CPD reales: el percentil mediano, contado por CPD, pasa de 81,3 a 91,0 (apartado anterior).

## 4.10 Conclusiones y limitaciones

| Conclusión | Evidencia |
|---|---|
| La demanda es muy predecible a corto plazo | MAPE del 2,94 % a 30 días (1,82 % en la primera semana), un 48 % mejor que el modelo ingenuo |
| Con los factores disponibles, las mejores ubicaciones para un CPD grande están en la periferia bien comunicada de Madrid y Barcelona | Puntuación multicriterio contrastada con los CPD reales (percentil mediano 88,7 por municipio; los pesos entre dimensiones se ajustaron sobre esos mismos CPD). Con los CPD no usados para ajustar no supera a la población del municipio (sección 4.15) |
| La punta del sistema ya es de verano y está creciendo | Récord de 45.772 MW el 23-07-2026 a las 14 h; en 2026 la punta de verano supera a la de invierno |
| La punta es predecible a 1 semana pero difícil a 30 días | MAPE de 2,78 % en los días 1-7 y de 5,92 % en los días 8-30; a 1 día, REE es el referente (0,78 %) |
| La temperatura es el principal factor externo de la demanda | Forma de U con mínimo a 18 °C; +24 % a 28 °C; −19 % de error al incluirla |
| La demanda nacional está estable; el crecimiento vendrá de nuevos consumos | Serie plana 2011-2025 y previsión de unos 265 TWh/año |
| El precio es poco predecible y muy volátil | Mejora pequeña frente al ingenuo; crisis de 2021-2023 y subida de 2026 |
| El perfil horario del precio ha cambiado por la solar | Valle de 25 €/MWh a mediodía en 2026 |
| El coste energético de un CPD grande es de decenas de M€ al año con gran incertidumbre | 25 M€ central (10-65 M€) para 50 MW |

**Limitaciones y mejoras previstas**:

- Añadir como variables el precio del gas (MIBGAS), los derechos de CO₂ y la previsión de producción eólica y solar de REE para mejorar el modelo de precio.
- Probar previsiones meteorológicas a más de 7 días (AEMET publica tendencias) para acercarse al 2,32 % del máximo teórico.
- Bajar al nivel municipal: la demanda por municipio no es pública en abierto. Se usará la demanda autonómica y la capacidad de acceso de la red en los nudos (REE) para el factor energético de la puntuación de viabilidad.
- Incluir peajes, cargos e impuestos de la tarifa de acceso de alta tensión en el coste (`cargos_eur_mwh`).

## 4.11 Indicadores territoriales de la integración

Variables nuevas por municipio (8.132, sin nulos) que alimentan las dimensiones de la puntuación y los costes. Las cifras salen de `data/processed/*.parquet`.

| Dimensión | Variable | Mediana | Mínimo | Máximo | Lectura |
|---|---|---|---|---|---|
| Conectividad | Cobertura FTTH (fracción) | 0,92 | 0 | 1 | 877 municipios con menos de la mitad de hogares con fibra: son rurales |
| Conectividad | Cobertura de 1 Gbps (fracción) | 0,90 | 0 | 1 | La mitad de los municipios supera el 90 % |
| Conectividad | Distancia al IXP (km) | 180,4 | 0,5 | 1.929 | 683 municipios a menos de 50 km de un punto neutro; los máximos son Canarias |
| Energía | Distancia a subestación de ≥ 220 kV (km) | 16,1 | 0,04 | 226,9 | 2.445 municipios a menos de 10 km |
| Energía | Distancia a subestación de ≥ 400 kV (km) | 27,0 | 0,2 | 1.483 | 5.822 municipios a menos de 40 km |
| Transporte | Distancia al puerto (km) | 141,9 | 2,0 | 377,7 | Solo cuenta si el CPD depende de cables o logística marítima |
| Suelo | Suelo industrial (% del término) | 0 | 0 | 53,9 | 3.998 municipios con algo de suelo industrial en OpenStreetMap |
| Suelo | Pendiente media (%) | 7,6 | 0,07 | 53,4 | 1.817 municipios con al menos el 80 % del terreno llano (< 5 %) |
| Suelo | Aceleración sísmica básica (g) | 0 | 0 | 0,25 | 2.608 municipios figuran en el anejo 1 de la NCSR-02; 5.524 valen 0 g |
| Agua | Estrés hídrico actual (`bws_score`, 0-5) | 3,7 | 0 | 5 | 3.358 municipios en la categoría más alta; se satura en 5 |
| Agua | Estrés hídrico en 2050 (0-5) | 4,6 | 0 | 5 | Sube en el escenario *business as usual* |
| Agua | Índice de estrés actual, sin tope | 3,7 | 0 | 7,6 | Distingue los municipios que la escala 0-5 empata en el máximo |
| Agua | Índice de estrés en 2050, sin tope | 4,6 | 0 | 7,6 | Mismo índice con el escenario de 2050 |
| Agua | Riesgo de sequía (0-5) | 3,1 | 1,8 | 3,6 | Poca dispersión entre municipios |
| Agua | Variabilidad interanual (0-5) | 2,3 | 1,5 | 5 | |
| Agua | Variabilidad estacional (0-5) | 1,5 | 0,6 | 2,7 | |

Puntos a tener en cuenta al interpretarlos:

- **Canarias distorsiona las distancias a la infraestructura peninsular** (punto neutro, subestación de 400 kV): sus municipios están a más de 1.000 km. La puntuación usa escala logarítmica y límites por percentiles para que no aplasten al resto, pero cualquier correlación sin separar las islas es engañosa.
- **Variables por comunidad** (renovables, salario, estudios superiores): solo tienen 19 valores distintos, así que identifican la región más que el municipio. Se usan en la puntuación, pero conviene no sobreinterpretarlas.
- **Redundancias**: el estrés hídrico actual y el de 2050 (y, con menos fuerza, las demás señales de Aqueduct), y las coberturas FTTH y de 1 Gbps, miden casi lo mismo. Cuentan dos veces la misma señal dentro de su dimensión; por eso el segundo criterio tiene menos peso.
- **Sismicidad**: la mayoría de municipios vale 0 g (no figuran en el anejo), por lo que la variable distingue sobre todo entre «listado» y «no listado».
- Las distancias son en línea recta desde el centroide del municipio.

### Nota de agua: de la saturación a una escala absoluta

La primera versión daba **0 a 415 de los 1.293 candidatos (32 %)**, incluidos Madrid, Tres Cantos y Alcobendas. Había tres causas:

1. El `bws_score` de Aqueduct se **satura en 5** a partir de un ratio extracciones/recurso de 1,6: 1.783 municipios empatan en el máximo.
2. La puntuación normaliza entre candidatos (min-max), así que el peor recibe 0 y **todos los empatados en el máximo sacaban 0**.
3. Había **una sola señal** (el estrés de la subcuenca): las alternativas agregadas de Aqueduct se correlacionan 0,96-0,99 con ella, así que no aportaban información nueva.

Solución (`src/cpd/etl/agua.py` y `src/cpd/viabilidad.py`):

- **Índice de estrés sin tope**, `estres_hidrico_indice = 1 + log2(ratio / 0,1)`, con la misma escala logarítmica de Aqueduct (1 = 10 % del recurso, 4 = 80 %, 5 = 160 %…; 0 por debajo del 5 %). Se calcula para el momento actual (`bws_raw`) y para 2050 (`bau50_ws_x_r`). En España va de 0 a 7,6 (mediana 3,7).
- **Tres indicadores nuevos** de Aqueduct (0-5): riesgo de sequía (`drr_score`), variabilidad interanual (`iav_score`) y estacional (`sev_score`).
- `Criterio` admite ahora una **escala absoluta** `(mejor, peor)`: la nota se calcula contra esos dos extremos fijos y no contra los demás candidatos. Es adecuada para variables con significado físico, donde «cuánto estrés» importa más que «más o menos que el vecino».

| Criterio de agua | Peso en la dimensión | Escala absoluta (mejor-peor) |
|---|---|---|
| Estrés hídrico actual (índice) | 35 % | 0-8 |
| Estrés hídrico en 2050 (índice) | 15 % | 0-8 |
| Riesgo de sequía | 30 % | 0-5 |
| Variabilidad interanual | 10 % | 0-5 |
| Variabilidad estacional | 10 % | 0-5 |

**Resultado** (`models/viabilidad/puntuacion_municipios.csv`): la nota de agua de los candidatos va de 19,3 a 82,5 (mediana 48,6) y **ya no hay ningún 0**.

| Municipio | Nota de agua | Antes |
|---|---|---|
| Madrid | 34,2 | 0 |
| Tres Cantos | 34,2 | 0 |
| Barcelona | 48,8 | — |
| Sevilla | 38,4 | — |
| Murcia | 26,9 (extrae el 756 % de su recurso) | — |
| Zaragoza | 63,9 | — |
| Bilbao | 66,0 | — |
| Lugo | 67,3 | — |

**Limitación.** Aqueduct mide el estrés de la **subcuenca donde está el municipio**. Las grandes ciudades se abastecen de embalses de otras subcuencas (Canal de Isabel II para Madrid, Ter-Llobregat para Barcelona), así que el estrés local **exagera el riesgo de suministro** de esos casos. La escala absoluta y el peso del 5 % de la dimensión limitan el efecto, pero no lo eliminan.

Cada ETL se ha verificado con tests sintéticos (`tests/etl/test_<módulo>.py`).

**Correlaciones** (Spearman, 7.975 municipios peninsulares, sin islas, Ceuta ni Melilla para que las distancias no queden dominadas por el mar). Ningún par de indicadores de dimensiones distintas supera |ρ| = 0,41, así que las dimensiones no se duplican entre sí:

| Par de indicadores | ρ |
|---|---|
| Distancia a subestación de 220 kV – distancia a salida de autovía | 0,41 |
| Cobertura de 1 Gbps – población | 0,40 |
| Población – distancia a salida de autovía | −0,38 |
| Grados-día de refrigeración – población | 0,36 |
| Distancia a subestación de 220 kV – población | −0,33 |
| Grados-día de refrigeración – estrés hídrico | 0,32 |

Las redundancias fuertes están **dentro** de cada dimensión (cobertura FTTH y de 1 Gbps; estrés hídrico actual y 2050), donde se reparte el peso. La comparación de los municipios con CPD frente al resto está en la sección 4.13 (SHAP y contraste).

## 4.12 Modelo de costes M2: CAPEX y OPEX por municipio

### Objetivo y decisión

Estimar para cada municipio cuánto costaría **construir (CAPEX)** y **operar (OPEX)** un CPD, con un rango bajo, central y alto. Código: `src/cpd/costes/`; salidas en `models/costes/`; se lanza con `python -m cpd costes`.

| Alternativa | ¿Elegida? | Motivo |
|---|---|---|
| ML supervisado para predecir el coste | No | No hay datos públicos de costes reales de CPD con los que entrenar; con pocos proyectos anunciados, sin desglose ni año homogéneo, un modelo aprendería ruido |
| **Modelo paramétrico *bottom-up*** | **Sí** | Cada partida es una fórmula explícita a partir de la potencia, la refrigeración y los indicadores del municipio: es transparente y explica *por qué* un municipio cuesta más |
| Coste fijo por MW | No | Daría el mismo precio en todos los municipios y no usaría ningún indicador territorial. Se conserva como base del CAPEX sobre la que actúan los factores |

No hay entrenamiento: los supuestos son constantes con nombre en `src/cpd/costes/supuestos.py`, cada una con su unidad y tipo de fuente. La mayoría son **órdenes de magnitud** de tipos de fuente (índices de consultoras, Uptime Institute, regulación de red) y deben contrastarse antes de usarlos en una decisión real. La excepción es el **coste por MW**, calibrado con una referencia externa: el *Data Centre Construction Cost Index 2025* de Turner & Townsend da **10,0 US$/W en Madrid**, unos **8,9 M€/MW** con ~1,12 US$/€ (antes se usaban 8,0 M€/MW). Es una fuente citada, no descargada ([enlace](https://reports.turnerandtownsend.com/data-centre-construction-cost-index-2025/data-centre-cost-trends)); se comprueba en `data/FUENTES.md`.

### Datos y fórmulas

Entradas: los indicadores de `cpd.territorio` (grados-día de refrigeración, pendiente, sismicidad, distancias a subestaciones, precio del suelo y del agua, salario, % renovable) y la **previsión mensual del precio de Mario** (`models/precio/prevision_mensual.csv`, con sus escenarios central, inferior y superior). Cada año de operación es un bloque de 12 meses y su precio es la media de ellos; si la vida útil supera la previsión se mantiene el último nivel anual. La previsión de precio de Arnau se descartó (ver la sección 9.7).

| Partida de CAPEX | Fórmula |
|---|---|
| Edificio e instalaciones | `P · coste_mw_base · f_tier · f_pendiente · f_sísmico` |
| Conexión eléctrica | Por debajo de 10 MW, coste fijo de distribución. Desde 10 MW: posición + `distancia a 220 kV · coste/km`; con P ≥ 100 MW y sin subestación de 400 kV a menos de 40 km se suma una subestación de transformación |
| Suelo (si se compra) | `m² de parcela · precio del suelo urbano · factor industrial` |
| Equipos TI (opcional) | Servidores y racks |
| Fotovoltaica propia (opcional) | `MWp · coste/MWp` |

| Partida de OPEX anual | Fórmula |
|---|---|
| Energía | `P · uso · PUE · 8.760 · (precio del año + peajes) − energía fotovoltaica · precio` |
| Agua | `P · uso · 8.760 · WUE · precio del agua` |
| Personal | `plantilla · salario medio de la comunidad · factor de coste de empresa` |
| Mantenimiento y otros | Porcentajes del CAPEX de edificio y total |
| Alquiler (si se alquila) | `m² · precio del suelo · rentabilidad · (1 + IPC)^(t−1)` |

Ajustes por municipio: el **PUE** y el **WUE** reales dependen de los grados-día de refrigeración (la variable de clima de Mario: más calor, más PUE), con el PUE acotado entre 1,05 y 2,0; el factor de pendiente va de 1,00 a 1,20 (tramos de 0, 5, 10, 15 y 25 %) y el sísmico de 1,00 a 1,08 (tramos de 0, 0,04, 0,08, 0,12 y 0,16 g, los de la NCSR-02). El **rango** bajo-alto ya no combina todos los extremos a la vez (antes, ×0,85 y ×1,20 con el precio inferior y superior, un caso que casi nunca ocurre): son los **percentiles 5 y 95 de 200 simulaciones de Monte Carlo** (apartado siguiente). Además se calculan el CO₂ (factor nacional corregido por la cuota renovable de la comunidad), el coste total en la vida útil (con y sin descuento) y, si se indica un ingreso por kW y mes, el ROI y el plazo de recuperación.

**Escenario de crisis**: sustituye los dos primeros años de la serie de precios por 167,5 €/MWh (media anual del spot de 2022) en los tres escenarios. El CAPEX no cambia.

**Avisos de encaje** por municipio: conexión eléctrica costosa (P ≥ 50 MW y subestación de 220 kV a más de 30 km), subestación de 400 kV lejana (P ≥ 50 MW y a más de 40 km), riesgo hídrico (refrigeración evaporativa o adiabática y estrés ≥ 4) y refuerzo sísmico (≥ 0,16 g).

### Incertidumbre: Monte Carlo

`src/cpd/costes/incertidumbre.py` repite el cálculo 200 veces (semilla 42, reproducible). En cada simulación:

- los **supuestos inciertos** se multiplican por un factor sorteado con distribución **triangular** entre un valor bajo y uno alto, con el valor central como moda (tabla `INCERTIDUMBRES` del módulo);
- la **trayectoria del precio eléctrico** se desplaza, con un único número aleatorio por simulación, hacia las bandas del 90 % de la previsión de Mario (que son sus percentiles 5 y 95). Así un año caro tiende a venir con otros años caros.

| Supuesto | Factor (bajo – alto) | Motivo |
|---|---|---|
| Coste por MW | ×0,80 – ×1,30 | Turner & Townsend: los mercados europeos van de unos 8 a 13 US$/W |
| Posición, línea, subestación de transformación y conexión de distribución | ×0,70 – ×1,50 | Costes unitarios de red: ±30-50 % según el trazado |
| Factor de suelo industrial | ×0,66 – ×1,20 | Entre un tercio y algo más de la mitad del urbano |
| Mantenimiento (% del CAPEX) | ×0,75 – ×2,00 | Del 1,5 % al 4 % del CAPEX de edificio |
| Otros: seguros, IBI (% del CAPEX) | ×0,50 – ×1,50 | Del 0,5 % al 1,5 % |
| Peajes y cargos | ×0,67 – ×1,40 | De 12 a 25 €/MWh según tarifa y periodo |
| Personal (FTE por MW) | ×0,60 – ×1,50 | De 0,6 a 1,5 personas por MW según automatización y escala |

Es la misma idea que las bandas de error de Mario (intervalos empíricos del backtesting), aplicada a un modelo sin serie histórica con la que medir el error.

### Tamaños de ejemplo

| Preset | Potencia TI | Tier | Refrigeración | Uso |
|---|---|---|---|---|
| edge | 1 MW | II | aire | 60 % |
| empresa | 10 MW | III | aire | 70 % |
| hyperscale | 100 MW | III | evaporativa | 80 % |

### Resultados

Medianas de los 8.132 municipios (todos con datos completos), con el precio previsto por Mario (`models/costes/resumen.json`). El rango bajo-alto son los percentiles 5 y 95 de la simulación (`_bajo` y `_alto` en el JSON):

| Preset | CAPEX (P5 – P95) | OPEX del año 1 | PUE real (mediana) | Avisos más frecuentes |
|---|---|---|---|---|
| edge (1 MW) | 9,0 M€ (8,1 – 10,7) | 1,2 M€ | 1,49 | Refuerzo sísmico (131 municipios) |
| empresa (10 MW) | 108,6 M€ (97,8 – 129,1) | 13,6 M€ | 1,49 | Refuerzo sísmico (131) |
| hyperscale (100 MW) | 963,0 M€ (850,6 – 1.148,5) | 131,4 M€ | 1,24 | Riesgo hídrico (3.358), subestación de 400 kV lejana (2.310), conexión costosa (1.621) |

- La **energía** es la partida dominante del OPEX (97,2 M€ de los 131,4 M€ del hyperscale) y el **edificio** la del CAPEX (916,7 M€ de 963,0 M€).
- El CAPEX varía por municipio sobre todo por la **conexión eléctrica** (empresa: de 93 a 243 M€, con el máximo en Haría, Lanzarote) y por la pendiente y la sismicidad.
- El **escenario de crisis** (2022) sube el OPEX del año 1 alrededor de un 50 % en los tres tamaños (48-50 %).
- **Calibración del clima**: el PUE se corrige con los grados-día de refrigeración de Mario. La equivalencia se ajustó con los 8.132 municipios: 77 °C·día por cada °C de temperatura media (r = 0,88) y 334 °C·día a 15 °C, la temperatura de referencia del PUE base.

**Análisis de sensibilidad** (`sensibilidad_coste_vida_util` en `models/costes/resumen.json`): cada supuesto se lleva a su extremo bajo y alto, uno a uno, y se mide cuánto oscila el coste total en la vida útil. Hyperscale (central: 2.516,9 M€):

| Supuesto | Oscilación del coste de vida útil |
|---|---|
| **Precio eléctrico** | **1.756 M€** |
| Coste por MW | 670 M€ |
| Mantenimiento (% del CAPEX) | 346 M€ |
| Peajes y cargos | 174 M€ |
| Otros (% del CAPEX) | 144 M€ |
| Personal (FTE por MW) | 49 M€ |

El orden es el mismo en edge y empresa. **La entrada más influyente de M2 es el modelo de precio de Mario**: más que el coste de construir. Por eso su previsión (y sus bandas) importa más que afinar los supuestos de coste.

Comprobación de orden de magnitud: el CAPEX central de un hyperscale de 100 MW debe caer entre 600 y 1.200 M€, el rango que suele citarse para proyectos anunciados en España. `python -m cpd costes` lo comprueba y devuelve un código de error si no se cumple. Con los supuestos actuales, la mediana (963,0 M€) y el mínimo (900 M€) están dentro del rango; el máximo (1.242 M€, municipio de Frigiliana) lo supera ligeramente.

### Limitaciones

- La mayoría de supuestos son órdenes de magnitud; solo el coste por MW tiene una referencia externa (Turner & Townsend, para Madrid). Los factores de la tabla de incertidumbre son un juicio razonado, no estimaciones estadísticas: el rango P5-P95 es tan bueno como esos factores.
- Sigue sin haber validación contra costes reales de CPD: no existe una serie pública con la que medir el error del modelo.
- Sin economías de escala: el coste por MW es el mismo para 1 MW que para 100 MW.
- El salto de 10 MW en la conexión es discontinuo: con 9,9 MW se paga la conexión de distribución y con 10 MW, la posición y la línea.
- Los salarios, el agua y los peajes se mantienen constantes (solo el alquiler sube con el IPC) y el agua tiene un único precio nacional, así que el estrés hídrico se refleja en los avisos y en la puntuación, no en el OPEX.
- La fotovoltaica usa unas horas equivalentes únicas para toda España y no vende excedentes.
- El suelo industrial no tiene fuente abierta: se usa el precio del suelo urbano con un factor de 0,5.
- El **ROI** del dashboard usa por defecto un ingreso todo incluido de 220 €/kW/mes por kW de TI vendido (alquiler mayorista de colocation de unos 130 €/kW/mes más la energía repercutida, porque el OPEX del modelo incluye la energía). Es un orden de magnitud: con 140 €/kW/mes, el alquiler sin energía, el CPD no se recuperaría nunca. El usuario lo cambia en la barra lateral.

## 4.13 Validación con CPD reales: clasificador y SHAP (M4)

Complementa la validación por percentiles de 4.9 con un modelo de aprendizaje automático. Código: `src/cpd/validacion/`; métricas en `models/validacion/metricas.json` y figuras `docs/figuras/13_validacion_*.png`; se lanza con `python -m cpd validar`.

**No es el modelo que da la puntuación ni los costes**: es una validación externa con dos preguntas: (1) ¿permiten los indicadores territoriales distinguir los municipios que ya tienen un CPD de los que no, incluso en una comunidad que el modelo no ha visto?; (2) ¿puntúa más alto la nota 0-100 de la plataforma en los municipios donde ya hay CPD?

| Alternativa | ¿Elegida? | Motivo |
|---|---|---|
| Regresión logística | Sí | Modelo lineal de referencia, interpretable y estable con pocos positivos |
| Random Forest | Sí | Captura no linealidades sin escalar; hojas de al menos 5 muestras |
| Gradient boosting (HGB) | Sí | Alternativa de árboles potenciados |
| `DummyClassifier` (prevalencia) | Sí, como suelo | Fija el nivel de «no saber nada» |
| Redes neuronales | No | Con tan pocos positivos sobreajustarían y serían opacas |
| Búsqueda de hiperparámetros | No | Con pocos positivos elegirlos por validación cruzada sobreajusta; se fijan de antemano |

El modelo de referencia se elige con un criterio fijado de antemano: el **mejor PR-AUC espacial agrupado** (con la etiqueta ampliada, el Random Forest). Para SHAP se usa el mejor modelo de **árboles** (admite `TreeExplainer` exacto).

**Etiqueta**: `hay_cpd`, si el municipio contiene al menos un centro de datos. La lista (`src/cpd/etl/centros_datos.py`) **une PeeringDB (69) con OpenStreetMap**: los elementos `telecom=data_center` y `building=data_center` (98 elementos, consulta Overpass del 03-12-2026, licencia ODbL), descartando los de OSM que están a menos de 500 m de uno de PeeringDB (22). Quedan **145 centros**, de los que 99 se asignan a municipios españoles (los otros 46 están fuera: Portugal, Francia, Andorra). Se amplió porque PeeringDB solo recoge centros de colocación y con 34 positivos las métricas tenían mucha varianza. Cada instalación se asigna al municipio cuyo contorno la contiene y, si cae fuera de todos (costa, límite simplificado), al de centroide más cercano a menos de 10 km; si no, queda sin asignar.

**Variables**: los indicadores numéricos de `cpd.territorio` (distancias, coberturas, clima, estrés hídrico, sismicidad, relieve, población, renovables, estudios, salario y precio del suelo). Se excluyen, con su motivo registrado en el JSON, las que filtran la etiqueta (`n_cpd_existentes`, `hay_cpd`, `dist_cpd_km`), las coordenadas, las marcas de imputación, las que dependen del CPD hipotético (`peso_cpd_red_ccaa_pct`) y las salidas de la puntuación.

**Validación**: `GroupKFold` de 5 particiones agrupando por comunidad autónoma, de modo que ninguna comunidad esté a la vez en entrenamiento y prueba y no se filtren vecinos. Se repite 5 veces con semillas distintas (42 más la repetición) y se compara con una partición aleatoria estratificada, que mide cuánto infla las métricas ignorar la geografía. Todo va dentro de un `Pipeline` (imputación por mediana, escalado solo en la logística) que se reajusta en cada partición. Métricas: ROC-AUC, **PR-AUC** (la principal; su referencia es la prevalencia y no 0,5) y recall entre los 100 municipios con más probabilidad.

**Sensibilidad**: se repite la validación espacial sin `poblacion_50km` ni `dist_ixp_km` (variables que codifican «ser gran ciudad») para ver si el modelo solo aprende que los CPD están en las ciudades.

**Explicabilidad**: SHAP (`TreeExplainer`) sobre el mejor modelo de árboles reentrenado con todos los municipios, sobre la probabilidad de CPD, comprobando la aditividad.

**Contraste con la puntuación**: la nota 0-100 se usa como si fuera la probabilidad de un clasificador y se mide con las mismas métricas. Es un contraste **optimista**, porque los pesos por defecto se ajustaron mirando estos mismos CPD.

### Resultados

Ejecución del 03-12-2026 (`models/validacion/metricas.json`): 145 centros (PeeringDB y OpenStreetMap), 99 asignados por contorno, en **51 municipios positivos de 8.132** (prevalencia del 0,63 %), repartidos en 14 comunidades (antes, 34 municipios en 9). Los 25 pliegues espaciales tienen positivos (antes, 21 de 25). Medias de 5 repeticiones, métricas agrupadas sobre las predicciones fuera de muestra:

| Modelo | ROC-AUC espacial | **PR-AUC espacial** | Recall en el top 100 (espacial) | ROC-AUC aleatoria | PR-AUC aleatoria | Recall top 100 (aleatoria) |
|---|---|---|---|---|---|---|
| Referencia (prevalencia) | 0,31 | 0,005 | 0,6 % | 0,49 | 0,006 | 1,2 % |
| Regresión logística | 0,90 | 0,256 | 37 % | 0,96 | 0,352 | 52 % |
| **Random Forest (elegido)** | 0,95 | **0,274** | 51 % | 0,97 | 0,326 | 56 % |
| Gradient boosting (HGB) | 0,93 | 0,260 | 49 % | 0,97 | 0,301 | 53 % |

<!-- figura: inf-13-validacion-cv | Validación cruzada espacial frente a aleatoria -->
![Validación cruzada espacial frente a aleatoria](figuras/13_validacion_cv.png)

- **Hay señal muy por encima del azar** aun prediciendo comunidades que el modelo no ha visto: un PR-AUC de 0,274 es unas 44 veces la prevalencia (0,0063). Pero la precisión absoluta es baja: entre los 100 municipios más probables, el modelo acierta unos 26 de los 51 con CPD (recall del 51 %); la mitad queda fuera.
- **Ignorar la geografía infla las métricas**: la partición aleatoria da un PR-AUC de 0,35 en la logística frente a 0,26 de la espacial.
- **Sensibilidad sin «gran ciudad»** (sin población a 50 km ni distancia al IXP): el PR-AUC espacial casi no cambia (Random Forest, 0,282; logística, 0,262; HGB, 0,261). El modelo reconstruye la señal urbana con otras variables (densidad, aeropuerto, suelo industrial), así que aprende sobre todo **dónde está hoy el mercado**.
- **SHAP** (Random Forest): las variables que más pesan son la población de hace 10 años (10,8 % de la importancia), la población (10,5 %), el % de suelo industrial (9,0 %), la densidad (8,8 %), la distancia al aeropuerto (8,5 %) y a la salida de autovía (8,0 %; menos distancia, más CPD). Pesan sobre todo las variables de tamaño urbano.

<!-- figura: inf-13-validacion-shap | SHAP del mejor modelo de árboles -->
![SHAP del mejor modelo de árboles](figuras/13_validacion_shap.png)

**Contraste con la puntuación 0-100**:

| Medida | Valor | Referencia |
|---|---|---|
| ROC-AUC de la puntuación como clasificador | 0,87 | 0,5 |
| Recall en sus 100 primeros municipios | 17,6 % | 1,2 % al azar |
| Puntuación media de los municipios con CPD / sin CPD | 63,5 / 46,9 | — |
| Spearman entre puntuación y probabilidad del modelo | 0,39 | — |
| Municipios en común entre ambos top 100 | 27 | — |
| ROC-AUC solo entre los 1.293 candidatos | 0,70 | 0,5 |

Por dimensión (ROC-AUC), las que mejor separan los municipios con CPD son transporte (0,93), suelo (0,89), talento (0,84) y conectividad (0,80); la energía apenas (0,65). **Clima (0,36) y agua (0,45) van al revés o no separan**: los CPD reales están en Madrid y Barcelona, más cálidas y con más estrés hídrico que el norte. No es un error: la puntuación valora lo que conviene a un CPD nuevo (refrigeración y agua más baratas), mientras que el mercado actual se ha instalado cerca de los clientes. Es la diferencia entre **idoneidad del sitio** y **ubicación del mercado**, y conviene explicarla en la defensa.

**Lectura honesta.** Con más CPD y más variados, el modelo de aprendizaje automático **mantiene la señal**, pero la puntuación encaja **peor** que con los 69 de PeeringDB: ROC-AUC de 0,90 a 0,87 y recall del top 100 del 27 % al 18 %. Era esperable: los pesos de la puntuación se revisaron con esos 69 centros de colocación, mientras que los CPD corporativos y públicos que añade OpenStreetMap se reparten de otra forma. Por eso esta es **la validación menos circular de las dos**: la etiqueta ya no es la misma con la que se eligieron los pesos.

<!-- figura: inf-13-validacion-contraste | Contraste con la puntuación -->
![Contraste con la puntuación](figuras/13_validacion_contraste.png)

**En el dashboard (decisión I17).** La probabilidad fuera de muestra del Random Forest con la partición espacial (cada municipio la recibe de un modelo que no ha visto su comunidad) se guarda en `models/validacion/probabilidad_municipios.csv` y se muestra como **parecido al mercado**: su percentil entre los 8.132 municipios. El 90 % de los municipios con CPD está por encima de 90 (mediana 98,9) y el resto, en torno a 50. La ficha lo cruza con la nota: con nota de 7 o más y parecido de 90 o más, «zona consolidada»; con buena nota y parecido menor, «posible oportunidad». Entre los 1.293 candidatos hay 273 del primer grupo y 119 del segundo (por ejemplo Guadarrama, nota 8,0 y parecido 73). La nota (calificación 1-10) no entra en el clasificador: sería una fuga y el contraste dejaría de ser independiente.

### Limitaciones

- **Pocos positivos** (51 municipios): todas las métricas tienen mucha varianza y un solo municipio mueve el recall varios puntos. No hay conjunto de prueba aparte.
- **Etiqueta incompleta y heterogénea**: PeeringDB es voluntario y OpenStreetMap lo editan colaboradores, así que ambos infrarrepresentan los CPD reales (parte de los «falsos positivos» pueden ser CPD sin registrar) y la calidad de las coordenadas varía. Tampoco distinguen tamaño: un armario y un campus cuentan igual.
- **Sesgo urbano**: los positivos se concentran en pocas áreas metropolitanas; el modelo aprende la geografía del mercado actual, no la idoneidad del sitio.
- Las variables por comunidad no varían dentro de ella y sirven en parte para identificarla; con la partición por comunidad no pueden memorizarse, pero tampoco aportan información municipal.
- **Correlación no es causalidad**: que el modelo asocie cercanía a un aeropuerto con «hay CPD» no demuestra que el aeropuerto atraiga CPD.

## 4.14 Comparación con la estructura de los modelos de Mario

Los modelos de previsión de Mario (consumo, punta y precio) son el estándar de rigor del proyecto. Esta sección los compara con los modelos de Arnau (M2, M4 y la puntuación) para decidir qué merecía imitarse.

### Fortalezas y debilidades de los modelos de Mario

| Fortalezas | Debilidades |
|---|---|
| Marco común (`ConfiguracionEntrenamiento` y `entrenar_y_guardar`), igual para consumo, punta y precio | El precio a 24 meses no mejora al ingenuo anual en MAE |
| Backtesting con origen móvil y siempre contra modelos ingenuos (MASE) | Solo 3 cortes mensuales (72 puntos) para el largo plazo |
| Intervalos empíricos a partir de los errores del backtesting (`bandas_de_error`) | Bandas a 10 años extrapoladas de errores a 24 meses |
| Comparación con una referencia externa (la previsión de REE) | Pesos de la puntuación revisados con los mismos 69 CPD que la validan |
| Resultados versionados (`metricas.json` y previsiones en CSV) | Normalización relativa (origen del fallo del agua) |
| Mucho volumen de datos: 5.800 días de demanda desde 2011 y 113.000 horas de precio | Sin variables exógenas de gas ni CO₂ |

### Los modelos de Arnau antes de la revisión

- **M2**: sin validación externa y con un rango que combinaba todos los extremos a la vez.
- **M4**: solo 34 municipios positivos.
- **Puntuación**: los pesos internos de las variables se eligieron a criterio, sin medir su efecto, y el agua se saturaba.

### Qué se ha imitado y mejorado

| Práctica de Mario | Adaptación | Sección |
|---|---|---|
| Intervalos de error (bandas) | Intervalos de probabilidad en M2 por Monte Carlo (P5-P95 de 200 simulaciones) | 4.12 |
| Referencia externa (REE) | Referencia externa para M2: Turner & Townsend, 10,0 US$/W en Madrid | 4.12 |
| Mucho volumen de datos | Más datos en M4: OpenStreetMap, de 34 a 51 positivos (+50 %) | 4.13 |
| Medir en lugar de suponer | Análisis de sensibilidad: tornado en M2 y estabilidad del ranking ante los pesos | 4.9 y 4.12 |
| Normalización relativa como debilidad | Escala absoluta opcional en la puntuación para variables con significado físico (agua) | 4.11 |

### Qué no se ha imitado y por qué

El **backtesting temporal** no aplica a M2, porque no hay una serie de costes reales de CPD con la que comparar, ni a M4, que es un corte transversal (un municipio, una etiqueta) y no una serie. El equivalente en M4 es la validación cruzada espacial por comunidad autónoma (sección 4.13), que cumple el mismo papel: medir el modelo con datos que no ha visto.

## 4.15 Fiabilidad de la nota municipal

Auditoría del 03-12-2026 de la puntuación 0-100 de `cpd.viabilidad`. Código de la validación: `src/cpd/fiabilidad.py`; cifras en `models/viabilidad/resumen.json` (`validacion_por_municipio`); se lanza con `python -m cpd puntuar`.

### Validación por municipio con referencia ingenua

Entre los 1.293 candidatos y contando cada municipio una vez, se mide el **ROC-AUC** de la nota: la probabilidad de que un municipio con CPD puntúe más que uno sin él (0,5 = azar). El intervalo del 95 % sale de 1.000 réplicas bootstrap estratificadas (semilla 42). Se compara con una **referencia ingenua**: ordenar los municipios solo por su población.

| Conjunto de CPD | Municipios con CPD | AUC de la nota | AUC solo con la población |
|---|---|---|---|
| **Grandes operadores** de colocation e hiperescala (principal) | 15 | **0,90** [0,81-0,96] | 0,89 [0,81-0,96] |
| Todos (PeeringDB y OpenStreetMap) | 49 | 0,70 [0,63-0,78] | 0,88 [0,81-0,93] |
| Solo OpenStreetMap, **no usados para ajustar** | 16 | 0,60 [0,45-0,73] | 0,78 [0,63-0,89] |

- **Conjunto principal**: los grandes operadores (Equinix, Digital Realty, Data4, NTT, Microsoft, Amazon…, lista en `OPERADORES_GRANDES`) son los comparables a un CPD grande como el que evalúa la plataforma. La nota los separa muy bien, pero **igual que la población**.
- **Muestra no vista**: los CPD que solo están en OpenStreetMap no se usaron para revisar los pesos (los municipios de PeeringDB se quitan también de los negativos). Ahí la nota **no se distingue del azar** (el intervalo incluye 0,5). Muchos son CPD de gobiernos y bancos, que se ubican donde está la organización y no por idoneidad del sitio. **Esta muestra no debe usarse para reajustar los pesos**: es la única independiente.
- Comparando municipios de tamaño parecido (cuartiles de población) la nota sigue separando (AUC 0,65-0,69), y en una regresión logística aporta información más allá de la población (p = 0,007). La nota no es solo «ciudad grande», pero tampoco predice mejor que ella dónde está hoy el mercado.

### Robustez interna

| Prueba | Resultado |
|---|---|
| Normalización min-max p2-p98 frente a rangos percentiles | Spearman 0,98; 41 de los 50 primeros coinciden |
| Variables sin dato (nota neutra 50) frente a 0 o 100 | 55 candidatos afectados (casi todos por `riesgo_sequia`), ninguno del top 50; cambio máximo 6,3 puntos |
| Pesos sorteados (Dirichlet) con concentración 40 / 10 / 3 | 8 / 7 / 1 de los 10 primeros siguen arriba; amplitud p05-p95 del puesto en el top 50: 43 / 134 / 372 puestos |
| Compensación entre dimensiones | Ningún municipio del top 50 tiene una dimensión por debajo de 25 |
| Potencia del CPD (5, 50 y 300 MW) | Antes, ranking idéntico; con la escala absoluta del peso en la red (decisión I09), hasta 2 puntos de cambio y el mismo top 10 |

### Limitaciones que siguen abiertas

- **Resolución**: entre el puesto 10 y el 50 hay solo 3,8 puntos. Por eso el dashboard muestra la **nota de 1 a 10 en medios puntos** (`viabilidad.calificacion`: 1 + 9 · puntuación / 100, redondeada a 0,5) y, junto al puesto, mostró su **rango p05-p95** si cambian los pesos (decisión I11) hasta que la decisión I22 fijó los pesos. La puntuación 0-100 se conserva para los cálculos y la validación.
- **Variables por comunidad**: el 23 % del peso está en variables casi constantes dentro de cada comunidad (distancia al IXP, renovables, estudios superiores, peso en la red). La comunidad explica el 61 % de la variación de la nota.
- **Escala relativa**: la nota compara candidatos entre sí, así que cambia con los filtros. Sevilla saca 51,6 por defecto y 41,7 si se exige un millón de habitantes a 50 km.
- **Variables que faltan**: la capacidad de acceso a la red eléctrica por nudo, el principal cuello de botella real, y el precio del suelo municipal.
- **Clima y agua** están correlacionadas (Spearman 0,63): en parte cuentan dos veces lo mismo.
