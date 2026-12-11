# 4 · Línea de comandos y Python

## Línea de comandos { #cli }

Todas las operaciones se lanzan con `python -m cpd <orden>` (o simplemente `cpd <orden>`) desde la carpeta del proyecto y con el entorno activado. `python -m cpd --help` muestra la ayuda, y `python -m cpd <orden> --help`, la de cada orden.

| Orden | Qué hace | Salida |
|---|---|---|
| `descargar` | Descarga, limpia y valida los datos de las 16 fuentes | `data/raw/`, `data/processed/` |
| `warehouse` | Construye el Data Warehouse en estrella | `data/warehouse/cpd.duckdb` |
| `entrenar consumo` | Valida y entrena los modelos de demanda | `models/consumo/` |
| `entrenar punta` | Igual para la potencia punta, con la comparación con REE | `models/punta/` |
| `entrenar precio` | Igual para el precio del mercado diario | `models/precio/` |
| `puntuar` | Nota de viabilidad de cada municipio | `models/viabilidad/` |
| `costes` | CAPEX y OPEX de los tres CPD de ejemplo en cada municipio | `models/costes/` |
| `validar` | Clasificador con validación espacial, SHAP y contraste con la nota | `models/validacion/`, figuras |

La opción general `-v` (`python -m cpd -v <orden>`) muestra el detalle de cada paso: cada consulta a una API, los reintentos, etc.

### Opciones de `descargar` { #descargar }

`--sin-ccaa`, `--sin-horaria`, `--sin-temperatura`, `--sin-municipios`, `--sin-transporte` y `--sin-territorio` omiten partes de la descarga. Están explicadas en [Datos y modelos desde cero](datos.md#descargar).

### Opciones de `puntuar` { #puntuar }

| Opción | Por defecto | Qué cambia |
|---|---|---|
| `--potencia-mw` | 50 | Potencia TI del CPD |
| `--pue` | 1,3 | PUE del CPD |
| `--factor-carga` | 0,75 | Uso medio de la potencia |
| `--poblacion-minima` | 5.000 | Habitantes mínimos del municipio |
| `--poblacion-50km-minima` | 100.000 | Habitantes mínimos a 50 km |
| `--excluir-islas` | no | Solo el sistema peninsular |
| `--comunidad` | toda España | Busca solo en esa comunidad (código: `MD`, `CT`…); se puede repetir |
| `--provincia` | todas | Busca solo en esa provincia (nombre del INE); se puede repetir |
| `--top` | 20 | Cuántos municipios muestra en pantalla |

Ejemplos:

```bash
# El mejor sitio para un CPD de 100 MW en Madrid o Cataluña
python -m cpd puntuar --potencia-mw 100 --comunidad MD --comunidad CT

# Un CPD eficiente (PUE 1,15) solo en la península, mostrando los 50 primeros
python -m cpd puntuar --pue 1.15 --excluir-islas --top 50
```

Cada ejecución sustituye el último resultado guardado en `models/viabilidad/`.

## Usar los modelos desde Python { #python }

Las previsiones y las funciones del simulador se pueden usar desde un script o un cuaderno de Jupyter:

```python
import pandas as pd
from cpd.models import consumo, precio

prevision_precio = pd.read_csv("models/precio/prevision_mensual.csv", parse_dates=["mes"])
prevision_demanda = pd.read_csv("models/consumo/prevision_mensual.csv", parse_dates=["mes"])

# CPD de 50 MW, PUE 1,3, al 75 % de media, desde enero de 2028
coste = precio.coste_energia_cpd(
    prevision_precio, potencia_it_mw=50, pue=1.3, factor_carga=0.75, cargos_eur_mwh=18
)
impacto = consumo.anadir_cpd(
    prevision_demanda, potencia_it_mw=50, pue=1.3, factor_carga=0.75, inicio="2028-01-01"
)

print(coste.groupby(coste["mes"].dt.year)[["coste_optimista_eur", "coste_eur", "coste_pesimista_eur"]].sum())
print(impacto[["mes", "consumo_cpd_mwh", "peso_cpd_pct"]].tail())
```

| Parámetro | Significado | Valores típicos |
|---|---|---|
| `potencia_it_mw` | Potencia de los equipos informáticos | 1-10 MW (edge y empresa), 50-200 MW (hyperscale) |
| `pue` | Energía total / energía TI | 1,1-1,2 muy eficiente; 1,3-1,5 habitual; más de 1,6 antiguo |
| `factor_carga` | Uso medio respecto a la potencia instalada | 0,6-0,85 |
| `cargos_eur_mwh` | Peajes y cargos que se suman al precio de mercado | 18 €/MWh en el modelo de costes |

## Ficheros de resultados { #resultados }

| Fichero | Contenido |
|---|---|
| `models/consumo/prevision_diaria.csv` y `prevision_mensual.csv` | Demanda a 90 días y a 10 años: `prediccion`, `inferior`, `superior` (MWh) |
| `models/punta/prevision_*.csv` | Punta horaria a 90 días y máxima mensual a 10 años (MW) |
| `models/precio/prevision_*.csv` | Precio a 90 días y medio mensual a 10 años (€/MWh) |
| `models/precio/perfil_horario.csv` | Desvío de cada hora sobre la media del día, por mes y tipo de día |
| `models/*/metricas.json` | Métricas del backtesting de cada modelo |
| `models/viabilidad/puntuacion_municipios.csv` | Nota, puntuación, notas por dimensión, motivo de exclusión… de cada municipio |
| `models/costes/costes_<tamaño>.csv` | CAPEX, OPEX, coste de la vida útil, CO₂ y avisos de cada municipio, con sufijos `_bajo` y `_alto` |
| `models/validacion/metricas.json` y `probabilidad_municipios.csv` | Clasificador, SHAP, contraste y parecido al mercado |

`inferior` y `superior` delimitan el **intervalo del 90 %**: se espera que 9 de cada 10 valores reales caigan dentro. Los CSV usan coma como separador y punto decimal.

## Consultas al Data Warehouse { #sql }

```python
from cpd.warehouse import consultar

# Precio medio de cada año
consultar("SELECT anio, round(avg(precio_spot_medio), 2) AS precio FROM vw_precio_diario GROUP BY anio ORDER BY anio")

# Municipios con 1 Gbps en casi todos los hogares, ordenados por cercanía al punto neutro
consultar("""
    SELECT m.nombre, c.cobertura_1gbps, c.dist_ixp_km, c.ixp_cercano
    FROM fact_conectividad_municipio c JOIN dim_municipio m USING (codigo_ine)
    WHERE c.cobertura_1gbps >= 0.99 ORDER BY c.dist_ixp_km LIMIT 10
""")
```

El esquema completo está en el [informe de almacenamiento](../03_almacenamiento.md).
