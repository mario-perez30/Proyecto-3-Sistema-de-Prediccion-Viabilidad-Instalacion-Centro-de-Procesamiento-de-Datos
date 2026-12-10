> 🌐 **Castellano** · [English](en/08_manual_usuario.md) · [Català](ca/08_manual_usuario.md)

# 8. Manual de usuario final

Este manual explica cómo usar la plataforma una vez instalada (ver el [manual de instalación](07_manual_instalacion.md)).

## 8.1 Línea de comandos

Todas las operaciones se lanzan con `python -m cpd <comando>` (o `cpd <comando>`) desde la carpeta del proyecto, con el entorno virtual activado. `python -m cpd --help` muestra la ayuda.

| Comando | Qué hace | Cuándo usarlo |
|---|---|---|
| `python -m cpd descargar` | Descarga de REE la demanda y los precios, y de AEMET la temperatura y su previsión a 7 días; los limpia, los valida y los guarda en el Data Lake | La primera vez y cada día que se quiera una previsión actualizada |
| `python -m cpd descargar --sin-ccaa` | Igual, sin la demanda por comunidad autónoma (más rápido) | Actualizaciones rápidas |
| `python -m cpd descargar --sin-temperatura` | Igual, sin AEMET | Si no hay clave de AEMET o AEMET no responde |
| `python -m cpd warehouse` | Carga el Data Warehouse DuckDB con las tablas limpias | Después de cada descarga |
| `python -m cpd entrenar consumo` | Valida y entrena los modelos de demanda y genera las previsiones | Después de cada descarga |
| `python -m cpd entrenar punta` | Igual para la potencia punta diaria y mensual; además compara la predicción a 1 día con la previsión oficial de REE | Después de cada descarga |
| `python -m cpd descargar --sin-horaria` | Descarga sin la demanda cada 5 minutos (la más lenta la primera vez) | Actualizaciones rápidas |
| `python -m cpd entrenar precio` | Lo mismo para el precio de la electricidad | Después de cada descarga |
| `python -m cpd puntuar` | Puntuación de viabilidad de todos los municipios para un CPD (opciones: `--potencia-mw`, `--pue`, `--factor-carga`, `--poblacion-minima`, `--excluir-islas`, `--comunidad`, `--provincia`, `--top`). Guarda `models/viabilidad/puntuacion_municipios.csv` | Para comparar ubicaciones |
| `python -m cpd descargar --sin-territorio` | Igual, sin los indicadores territoriales (conectividad, red eléctrica, relieve, sismicidad, agua, renovables y socioeconomía) | Actualizaciones rápidas o si OpenStreetMap o WRI no responden |
| `python -m cpd costes` | CAPEX y OPEX de un CPD de 1, 10 y 100 MW (edge, empresa y hyperscale) en todos los municipios. Escribe `models/costes/costes_<preset>.csv` y `resumen.json` y comprueba que el CAPEX hyperscale cae en el rango de referencia | Después de `entrenar precio` o al cambiar un supuesto |
| `python -m cpd validar` | Valida con los CPD de PeeringDB: clasificador con validación espacial, SHAP y contraste con la puntuación. Escribe `models/validacion/metricas.json` y las figuras `13_validacion_*.png` | Para comprobar si la puntuación y los indicadores explican dónde está el mercado |
| `python -m cpd descargar --sin-municipios` | Descarga sin los municipios ni su clima | Actualizaciones rápidas |
| `python -m cpd descargar --sin-transporte` | Igual, sin las distancias a la autovía y al aeropuerto | Si OpenStreetMap no responde |
| `python -m cpd puntuar --comunidad MD --comunidad CT` | Busca solo en esas comunidades (por código). `--provincia Sevilla` hace lo mismo con provincias (nombre del INE); si se usan las dos opciones, el municipio debe cumplir ambas. Sustituye el último resultado guardado | Para elegir dentro de una zona |
| `python -m cpd -v <comando>` | Muestra el detalle del proceso (cada consulta a la API, etc.) | Para seguir el progreso o diagnosticar |

### Ejemplo: descargar los datos

```
> python -m cpd descargar
[OK] demanda_diaria: 5802 filas (2011-01-01 00:00:00 → 2026-11-19 00:00:00), huecos=0
[OK] demanda_ccaa_mensual: 2520 filas (2015-01-01 00:00:00 → 2026-08-01 00:00:00), huecos=0
[OK] precio_horario: 113016 filas (2013-12-31 23:00:00+00:00 → 2026-11-22 22:00:00+00:00), huecos=0
[OK] temperatura_diaria: 5803 días (2011-01-01 → 2026-11-20), sin dato=0, estaciones de media=17.7
[OK] prevision_temperatura: 7 días (2026-11-23 → 2026-11-29)
```

`[OK]` indica que la tabla ha pasado la validación (sin duplicados ni valores fuera de rango). `[REVISAR]` indica que hay algo que mirar en `data/processed/validacion_electricidad.json`.

### Ejemplo: entrenar un modelo

```
> python -m cpd entrenar consumo
Datos: {'desde': '2011-01-01', 'hasta': '2026-11-22', 'dias': 5805}

Corto plazo (backtesting diario)
  modelo                         MAE          RMSE   MAPE %   MASE
  gradient_boosting         21,395.1      28,264.8     2.94   0.71
  gb_sin_temperatura        26,622.9      33,948.9     3.65   0.88
  gb_climatologia           24,182.4      30,504.9     3.34   0.80
  gb_temperatura_real       16,490.3      21,147.1     2.32   0.55
  ingenuo_semanal           41,251.5      56,689.9     5.69   1.37
  ingenuo_anual             35,762.4      49,543.8     4.89   1.18

Largo plazo (backtesting mensual)
  modelo                         MAE          RMSE   MAPE %   MASE
  holt_winters             610,593.9     808,992.0     2.78   0.89
  ingenuo_anual            722,125.1     947,217.1     3.32   1.05
```

(Las fechas en UTC de la tabla de precios corresponden a la medianoche y a las 23:00 hora de Madrid.)

Cómo leer la tabla:

- **MAE**: error medio en las unidades de la serie (MWh/día para el consumo, €/MWh para el precio).
- **MAPE %**: error medio en porcentaje (no se muestra para el precio porque hay días a 0 €/MWh).
- **MASE**: error comparado con el modelo ingenuo semanal. Por debajo de 1, el modelo mejora al ingenuo.

El modelo bueno es el que tiene **menor MAE y MASE** que los modelos ingenuos.

`gradient_boosting` es el modelo que se guarda y se usa: con temperatura, la previsión de AEMET para los primeros 7 días y la temperatura normal después. Las variantes `gb_*` solo se calculan para comparar (sin temperatura, con la normal desde el primer día y con la real, que es el máximo teórico).

## 8.2 Resultados que se generan

| Fichero | Contenido | Columnas |
|---|---|---|
| `models/consumo/prevision_diaria.csv` | Demanda de los próximos 90 días | `fecha`, `prediccion`, `inferior`, `superior` (MWh) |
| `models/consumo/prevision_mensual.csv` | Demanda de los próximos 10 años | `mes`, `prediccion`, `inferior`, `superior` (MWh) |
| `models/punta/prevision_diaria.csv` | Punta horaria de los próximos 90 días | `fecha`, `prediccion`, `inferior`, `superior` (MW) |
| `models/punta/prevision_mensual.csv` | Punta máxima de cada mes de los próximos 10 años | `mes`, `prediccion`, `inferior`, `superior` (MW) |
| `models/precio/prevision_diaria.csv` | Precio de los próximos 90 días | `fecha`, `prediccion`, `inferior`, `superior` (€/MWh) |
| `models/precio/prevision_mensual.csv` | Precio medio mensual de los próximos 10 años | `mes`, `prediccion`, `inferior`, `superior` (€/MWh) |
| `models/precio/perfil_horario.csv` | Desvío de cada hora sobre la media del día | `mes`, `laborable`, `hora`, `desvio_eur_mwh` |
| `models/*/metricas.json` | Métricas de validación de cada modelo | — |
| `models/costes/costes_<preset>.csv` | CAPEX, OPEX, coste en la vida útil y CO₂ de cada municipio, con sufijos `_bajo` y `_alto` para el rango, y los avisos de encaje | `codigo_ine`, `capex_*`, `opex_*`, `coste_*`, `co2_*`, `avisos` (importes en €) |
| `models/costes/resumen.json` | Estadísticos por preset, extremos, desglose y efecto del escenario de crisis | — |
| `models/validacion/metricas.json` | Métricas del clasificador, sensibilidad, SHAP y contraste con la puntuación | — |

`inferior` y `superior` delimitan el **intervalo del 90 %**: se espera que 9 de cada 10 valores reales caigan dentro.

Los CSV se abren directamente con Excel (separador coma, punto decimal).

## 8.3 Uso desde Python: simular un CPD

```python
import pandas as pd
from cpd.models import consumo, precio

prevision_precio = pd.read_csv("models/precio/prevision_mensual.csv", parse_dates=["mes"])
prevision_demanda = pd.read_csv("models/consumo/prevision_mensual.csv", parse_dates=["mes"])

# CPD de 50 MW de potencia TI, PUE 1,3, funcionando al 75 % de media, desde enero de 2028
coste = precio.coste_energia_cpd(prevision_precio, potencia_it_mw=50, pue=1.3, factor_carga=0.75,
                                 cargos_eur_mwh=0)
impacto = consumo.anadir_cpd(prevision_demanda, potencia_it_mw=50, pue=1.3, factor_carga=0.75,
                             inicio="2028-01-01")

print(coste.groupby(coste["mes"].dt.year)[["coste_optimista_eur", "coste_eur", "coste_pesimista_eur"]].sum())
print(impacto[["mes", "consumo_cpd_mwh", "peso_cpd_pct"]].tail())
```

| Parámetro | Significado | Valores típicos |
|---|---|---|
| `potencia_it_mw` | Potencia de los equipos informáticos | 5-20 MW (mediano), 50-200 MW (hiperescala) |
| `pue` | *Power Usage Effectiveness*: energía total / energía TI | 1,1-1,2 (muy eficiente), 1,3-1,5 (habitual), > 1,6 (antiguo) |
| `factor_carga` | Uso medio respecto a la potencia instalada | 0,6-0,85 |
| `cargos_eur_mwh` | Peajes, cargos e impuestos que se suman al precio de mercado | Depende de la tarifa de acceso |

## 8.4 Consultas al Data Warehouse

```python
from cpd.warehouse import consultar
consultar("SELECT * FROM vw_precio_diario WHERE fecha >= '2026-01-01' ORDER BY fecha")
```

El esquema completo está en el [informe de almacenamiento](03_almacenamiento.md).

## 8.5 Dashboard

### Arrancarlo

Con el entorno virtual activado y los datos descargados (manual de instalación, apartado 7.4):

```powershell
streamlit run app.py
```

Se abre en el navegador en `http://localhost:8501`. Para cerrarlo, pulsa Ctrl+C en la terminal.

### Uso paso a paso

1. **Describe el CPD** arriba de la barra lateral: elige un *tamaño de referencia* (edge, empresa o hyperscale) y ajusta la potencia TI (por ejemplo 50 MW). El PUE (toma el típico de la refrigeración elegida: 1,50 con aire, 1,08 con inmersión; se puede retocar), el factor de carga, el Tier y la refrigeración están en el bloque plegado **Detalles técnicos del CPD**.
2. **Elige la zona** (comunidades o provincias; vacío = toda España). En el bloque plegado **Filtros** están los habitantes mínimos del municipio (0 por defecto, es decir, sin filtro) y a 50 km, y "Solo sistema peninsular".
   Si el CPD tiene **requisitos** (por ejemplo, un cliente que exige un 60 % de energía renovable, menos de 2 ms hasta el punto neutro o poco consumo de agua), ponlos en el bloque plegado **Requisitos del CPD**: los municipios que no los cumplen quedan excluidos y la ficha dice por qué. Si ningún municipio cumple todo a la vez, el dashboard no se rompe: avisa y dice cuántos municipios quita cada filtro por sí solo, para saber cuál relajar.
3. **Los pesos de la nota son fijos**: los del perfil «CPD grande» aprobados en el Gate 2 (sección 4.9). No se pueden cambiar desde el dashboard (decisión I22).
4. Baja hasta **02 · Los mejores municipios** y mira la tabla de los 150 mejores. Con los botones descargas en CSV esos 150 o todos los municipios.
5. En **03 · Simulador de costes**, escribe o elige un municipio. Verás su puntuación, el consumo y el coste de la energía del primer año (con el rango entre el precio bajo y el alto previstos; es la misma cifra que la partida «Energía» de la ficha del mapa), su peso en la red, su clima y la distancia a la autovía y al aeropuerto más cercanos. En "Comparar con" añade otros municipios para verlos lado a lado. Al final, el gráfico de la **demanda eléctrica nacional a 10 años** muestra la previsión con su intervalo y la misma demanda sumando el CPD.
6. Para cambiar el **idioma** (Castellano, English o Català), usa el selector de arriba del todo de la barra lateral: se conserva todo lo que hayas elegido.

### Cómo interpretar los resultados

- La **nota** va de 1 a 10 en medios puntos y sale de una puntuación 0-100 (visible en la comparación del simulador, en las descargas en CSV del ranking y al pasar el ratón por la nota de la ficha). Es relativa: compara cada municipio con el resto de candidatos, no es una probabilidad de éxito.
- Mira el **rango de puestos** además del puesto: «entre el 458º y el 641º» indica dónde quedaría el municipio si los pesos cambiaran un poco. Dos municipios con la misma nota o con rangos que se solapan no se distinguen de verdad.
- El **parecido al mercado** (0-100) dice cuánto se parece el municipio a los que ya tienen un CPD, según el modelo de aprendizaje automático de la validación. No es otra nota: mide dónde está hoy el mercado. Una nota alta con un parecido bajo puede ser una oportunidad (sitio bueno donde aún no hay competencia) o un aviso (algo que la nota no ve, como la capacidad de la red).
- El bloque **Contexto del municipio** da datos que no entran en la nota pero ayudan a valorar el sitio: zona inundable de 100 años (con aviso si supera el 5 % del término), humedad media, racha máxima de viento, paro registrado, población de 65 años o más y renta por persona. Pasa el ratón por cada dato para ver su fuente.
- Si eliges una **zona**, la nota se recalcula solo con sus municipios: un 85 en Andalucía y un 85 en Madrid no significan lo mismo.
- Las distancias de **transporte** son en línea recta desde el centroide del municipio, no por carretera. Conviene comprobar el acceso real de la parcela.
- Un municipio **excluido** no aparece en el ranking; en el simulador se indica el motivo.
- El **coste** es solo de la energía. No incluye la inversión, el personal ni el agua.
- La puntuación ya tiene en cuenta la fibra, el punto neutro, la subestación, el relieve, la sismicidad y el estrés hídrico. Mientras no se descargue AEMET, la dimensión de clima queda sin datos y su peso se reparte entre las demás.
- Los **costes** son estimaciones con supuestos aproximados: sirven para comparar municipios entre sí, no como presupuesto.

### Mapa y costes

La sección **01 · Explora el mapa** es la entrada principal. El dashboard es una sola página: las secciones se recorren bajando. Con el interruptor **Ver CPD reales** se pintan encima los CPD de PeeringDB (puntos rosa); un clic en uno de ellos no cambia el municipio elegido.

1. En la barra lateral, elige un *tamaño de referencia* (edge de 1 MW, empresa de 10 MW o hyperscale de 100 MW): rellena la potencia, el factor de carga, el nivel Tier y la refrigeración. Puedes cambiar cada uno después en **Detalles técnicos del CPD**. En el bloque **Costes** elige si el suelo se **compra** (entra en el CAPEX) o se **alquila** (entra en el OPEX), la vida útil el **ingreso por alquiler de potencia** (€/kW/mes, precio todo incluido por kW de TI vendido; 0 = sin ingresos) para calcular el retorno de la inversión y, si quieres ver el efecto de una crisis de precios, marca el escenario tipo 2022.
2. En el mapa elige cómo colorear (nota global de 1 a 10 o la nota 0-100 de una dimensión, por ejemplo conectividad). El mapa muestra toda España a la vez, con las Canarias en un recuadro abajo a la izquierda; se puede acercar, pero no alejar más ni arrastrarlo fuera de España. El color va de rojo (menos viable) a verde (más viable), con la leyenda encima del mapa; gris es un municipio excluido por los filtros. Si distingues mal el rojo y el verde, activa **Modo daltónico** junto a los controles del mapa: el mapa pasa a una escala de morado a amarillo.
3. Haz **clic en un municipio** o búscalo por nombre. A la derecha aparece su ficha: nota de 1 a 10, puesto, el parecido al mercado con su lectura, el radar de dimensiones y el contexto del municipio. **Debajo del mapa**, a todo el ancho, aparecen sus costes: CAPEX, OPEX del primer año, coste de la vida útil y CO₂ con su rango (de optimista a pesimista), el desglose por partidas y el OPEX año a año, y debajo el **retorno de la inversión** (ROI en la vida útil y años para recuperar el CAPEX) y los **recursos** del CPD: energía y agua al año, plantilla, parcela, racks y servidores.
4. Lee los **avisos de encaje**: indican, por ejemplo, que la subestación de 400 kV está lejos para un CPD grande o que hay riesgo hídrico con refrigeración evaporativa.
