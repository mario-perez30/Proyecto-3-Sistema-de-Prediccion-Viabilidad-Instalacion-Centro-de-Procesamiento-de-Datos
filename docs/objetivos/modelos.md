# Objetivos 7 y 10 · Modelos y series temporales

La plataforma tiene cinco modelos. Cada uno responde a una pregunta distinta y se valida contra una referencia:

| Modelo | Pregunta | Tipo | Referencia con la que se compara |
|---|---|---|---|
| [Previsión eléctrica](#prevision) | ¿Cómo evolucionarán la demanda, la punta y el precio? | Aprendizaje automático (corto plazo) y series temporales (10 años) | Modelos ingenuos y la previsión oficial de REE |
| [Nota de viabilidad](#nota) | ¿Qué municipios son los más adecuados? | Análisis multicriterio | Los CPD que ya existen |
| [Costes CAPEX y OPEX](#costes) | ¿Cuánto cuesta construir y operar el CPD aquí? | Modelo paramétrico con simulación de Monte Carlo | Índice de costes de construcción de Turner & Townsend |
| [Parecido al mercado](#mercado) | ¿Se parece este municipio a los que ya tienen CPD? | Aprendizaje automático (clasificación) | Un clasificador que no sabe nada (prevalencia) |
| Simulador | ¿Qué pasa si cambio el CPD? | Combina los anteriores | — ([página propia](simulador.md)) |

## Previsión eléctrica: demanda, punta y precio { #prevision }

**Qué hace.** Prevé la demanda nacional diaria (90 días) y mensual (10 años), la potencia punta y el precio del mercado diario, siempre con un **intervalo del 90 %**.

| Horizonte | Modelo | Por qué |
|---|---|---|
| Días | **Gradient boosting** (`HistGradientBoostingRegressor`) con calendario, festivos, puentes, retardos, medias móviles, eventos y temperatura | Capta efectos no lineales (la U de la temperatura, los puentes) y se valida bien con mucho histórico. Predicción recursiva: cada día predicho alimenta al siguiente |
| 10 años, consumo y punta | **Holt-Winters** con tendencia amortiguada sobre el logaritmo | Sigue la estacionalidad anual sin extrapolar una línea recta durante 10 años |
| 10 años, precio | **AR(1) con reversión a la media** sobre el logaritmo | Tras una crisis, el precio vuelve poco a poco a su media; el intervalo queda acotado |

**Cómo se entrena y se valida.** Con **validación de origen móvil** (*walk-forward*), que respeta el orden del tiempo: 12 cortes de 30 días para el corto plazo y 3 cortes de 24 meses para el largo. En cada corte se entrena solo con el pasado. Todas las variables se calculan con información anterior al día a predecir, y un test comprueba que no hay **fuga de información**. El intervalo del corto plazo se calibra con los errores reales del backtesting; el del largo plazo, simulando 1.000 trayectorias.

**Resultados.**

| Modelo | Error | Frente a la referencia |
|---|---|---|
| Demanda a 30 días | MAPE del **2,94 %** (1,82 % la primera semana) | Un 48 % menos de error que el ingenuo semanal |
| Demanda a 10 años | MAPE del 2,78 % a 24 meses | Mejor que el ingenuo anual (3,32 %) |
| Punta a 30 días | MAPE del 5,19 % | Mejor que los ingenuos; a 1 día, REE es mejor (0,78 % frente a 2,04 %) |
| Precio a 30 días | Error medio de 29,0 €/MWh, R² de 0,53 | Algo mejor que el ingenuo semanal (30,7 €/MWh) |

Las pruebas que llevaron a estos modelos (cuatro formas de usar la temperatura, un modelo por horizonte para la punta, Holt-Winters frente a reversión a la media en el precio) están en los [experimentos de previsión](../experimentos/prevision.md).

![Previsión del consumo a 10 años](../figuras/08_prevision_consumo.png)

## Nota de viabilidad { #nota }

**Qué hace.** Da a cada municipio una **nota de 1 a 10** para el CPD configurado.

**Cómo se calcula** (`src/cpd/viabilidad.py`):

1. Se calculan 26 variables (criterios) del municipio para ese CPD (por ejemplo, el peso de su consumo sobre la demanda de la comunidad).
2. Se **excluyen** los municipios que no cumplen los filtros (habitantes mínimos, zona) ni los **requisitos** del CPD (renovables, latencia, agua).
3. Cada variable se pasa a una escala de 0 a 100 **entre los candidatos** (recortando a los percentiles 2 y 98), salvo las de agua y peso en la red, que usan una **escala absoluta** porque tienen significado físico.
4. Las variables se agregan en **siete dimensiones** y las dimensiones, con sus pesos, en una puntuación de 0 a 100, que se convierte en la nota de 1 a 10 en medios puntos.

| Dimensión | Peso | Qué mide |
|---|---|---|
| Talento | 25 % | Población a 50 km, crecimiento, estudios superiores |
| Clima | 20 % | Grados-día de refrigeración, días ≥ 35 °C, máxima absoluta |
| Conectividad | 20 % | Distancia al punto neutro, fibra de 1 Gbps y FTTH |
| Transporte | 15 % | Salida de autovía, aeropuerto, puerto |
| Energía | 10 % | Peso en la red de la comunidad, subestaciones de 220 y 400 kV, % renovable, sistema peninsular |
| Suelo | 5 % | Densidad periurbana, terreno llano, sismicidad, suelo industrial |
| Agua | 5 % | Estrés hídrico actual y en 2050, sequía, variabilidad |

**Por qué multicriterio y no aprendizaje automático.** No existe una etiqueta de «municipio viable». Usar como etiqueta los CPD existentes enseñaría al modelo dónde está **hoy** el mercado (las grandes ciudades), no dónde **convendría** construir. El análisis multicriterio es transparente (cada nota se explica por sus dimensiones) y responde a los cambios del CPD. Los pesos (perfil «CPD grande») se aprobaron en la revisión con el profesorado (Gate 2) y no cambian en el dashboard.

Cómo se llegó a estos pesos y escalas, y cuánto se fía uno de la nota, está en los [experimentos de la nota](../experimentos/puntuacion.md).

## Costes CAPEX y OPEX { #costes }

**Qué hace.** Estima cuánto cuesta **construir** (CAPEX) y **operar** (OPEX) el CPD en cada municipio, con un intervalo del 90 %, el coste de toda la vida útil, el CO₂ y el retorno de la inversión (`src/cpd/costes/`).

**Cómo.** Es un modelo **paramétrico *bottom-up***: cada partida es una fórmula explícita.

| CAPEX | OPEX anual |
|---|---|
| Edificio e instalaciones: potencia × coste por MW × factores de Tier, pendiente y sismicidad | Energía: potencia × carga × PUE corregido por el clima × 8.760 h × (precio previsto + peajes) |
| Conexión eléctrica: según la potencia y la distancia a la subestación | Agua: según el WUE de la refrigeración y el clima |
| Suelo, si se compra: parcela × precio del suelo de la provincia | Personal: plantilla × salario de la comunidad |
| Equipos TI y fotovoltaica, opcionales | Mantenimiento, seguros y alquiler del suelo, si se alquila |

El **coste por MW** está calibrado con el índice de Turner & Townsend de 2025 (10,0 US$/W en Madrid, unos 8,9 M€/MW). El **intervalo** sale de 200 simulaciones de Monte Carlo que sortean los supuestos inciertos y la trayectoria del precio eléctrico.

**Por qué paramétrico y no aprendizaje automático.** No hay datos públicos de costes reales de CPD con los que entrenar: con unos pocos proyectos anunciados, sin desglose ni año común, un modelo aprendería ruido. El modelo paramétrico explica **por qué** un municipio cuesta más. Ver los [experimentos de costes](../experimentos/costes.md).

## Parecido al mercado { #mercado }

**Qué hace.** Para cada municipio, dice cuánto se parece a los que ya tienen un CPD (de 0 a 100). Se muestra en la ficha **junto a la nota, sin mezclarse con ella**, porque miden cosas distintas.

**Cómo se entrena** (`src/cpd/validacion/`):

- **Etiqueta**: `hay_cpd`, si el municipio tiene al menos uno de los 145 CPD reales (PeeringDB y OpenStreetMap): 51 municipios de 8.132.
- **Variables**: los indicadores territoriales, quitando los que filtran la etiqueta, las coordenadas y la propia nota.
- **Modelos**: regresión logística, **Random Forest** (el elegido) y gradient boosting, frente a un clasificador que predice siempre la prevalencia.
- **Validación cruzada espacial**: 5 particiones agrupadas por comunidad autónoma, repetidas 5 veces, para medir el modelo en comunidades que no ha visto.
- **Métrica principal**: PR-AUC, la adecuada con tan pocos positivos. Explicabilidad con **SHAP**.

**Resultado**: PR-AUC espacial de **0,274**, unas 44 veces la prevalencia. El municipio recibe la probabilidad de un modelo que no ha visto su comunidad, y la ficha la muestra como percentil. Ver los [experimentos de validación](../experimentos/validacion.md).
