# M2 · CAPEX y OPEX

## Objetivo

Estimar, para cada uno de los 8.131 municipios, **cuánto costaría construir (CAPEX) y operar (OPEX) un CPD** de un tamaño dado, con un rango bajo/central/alto, el OPEX año a año durante la vida útil, el CO2 asociado y, si se indica un ingreso, el ROI y el plazo de recuperación. Responde a «¿cuánto cuesta aquí?» mientras que [M1](m1-nota-territorial.md) responde a «¿qué tan favorable es el territorio?».

- Código: `src/p3_planificacion_cpd/costes/` (`parametros.py`, `ajustes.py`, `prevision.py`, `modelo.py`, `avisos.py`, `ejecutar.py`, `figuras.py`).
- Configuración: `config/costes.yaml` (todos los supuestos con fuente, año y marca de aproximación) y `config/presets.yaml` (tamaños, D08).
- Ejecución: `uv run python -m p3_planificacion_cpd.costes`.
- Salidas: `data/gold/costes_<preset>.parquet` (una fila por municipio), `data/gold/costes_<preset>_serie_opex.parquet` (OPEX por año en formato largo) y `reports/metricas/m2_costes.json`.

## Decisión del modelo

| Alternativa | ¿Elegida? | Motivo |
|---|---|---|
| ML supervisado (predecir CAPEX/OPEX) | No | No existen datos públicos de costes reales de CPD con los que entrenar (D06). Con los pocos proyectos anunciados, sin desglose ni año homogéneo, un modelo aprendería ruido. |
| **Modelo paramétrico bottom-up** | **Sí** | Cada partida se calcula con una fórmula explícita a partir de la potencia, la refrigeración y los indicadores del municipio. Es transparente, permite cambiar cualquier supuesto en `config/costes.yaml` y explica **por qué** un municipio cuesta más (pendiente, distancia a la subestación, calor, salario, precio del suelo). |
| Coste unitario simple por MW | No | Un único €/MW da el mismo precio en todos los municipios y no usa ninguno de los indicadores territoriales, que es lo que el proyecto quiere comparar. Se conserva como la base del CAPEX (`coste_mw_base_eur`) sobre la que actúan los factores. |

## Datos de entrada

- Indicadores: `data/silver/indicadores.parquet` (la tarea decía `data/gold/`, pero los indicadores municipales viven en silver; ver bitácora). Columnas usadas: `temp_media_anual`, `pendiente_media_pct`, `sismicidad_ab_g`, `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km`, `precio_suelo_urbano_eur_m2`, `precio_agua_eur_m3`, `salario_medio_eur`, `pct_renovable` (CCAA) y, para los avisos, `estres_hidrico_score`. Si falta una columna o hay nulos, el modelo falla indicando cuál.
- Precio eléctrico: `data/gold/prevision_precio_electrico.parquet` de [M3](m3-precio-electrico.md) (`anio`, `precio_central_eur_mwh`, `precio_bajo_eur_mwh`, `precio_alto_eur_mwh`, 15 años desde 2027). Si el fichero no existe se usa un precio plano de `config/costes.yaml` con un `UserWarning`. Si la vida útil supera la previsión se repite el último precio.
- Parámetros del CPD (`ParametrosCPD`, dataclass inmutable): `potencia_it_mw`, `tier`, `refrigeracion`, `uso` (0-1), `vida_util_anios`, `terreno` (compra o alquiler) y, opcionales, `pue_objetivo`, `fv_mwp`, `ingreso_eur_kw_mes` e `incluir_equipos_ti` (desactivado por defecto) y `escenario_crisis` (desactivado por defecto). `ParametrosCPD.desde_preset()` lee `config/presets.yaml`.

Derivados con ratios de config (`derivar`): parcela = MW · m²/MW; edificio = MW · m²/MW; racks = ⌈kW de TI / kW por rack⌉ (la densidad depende de la refrigeración); servidores = racks · servidores por rack; plantilla = máx(mínimo, MW · FTE/MW).

## Fórmulas

Notación: P = potencia de TI (MW), u = uso, h = 8.760 h/año, t = año (1 a la vida útil). El factor de obra es `f_pend · f_sism`.

**CAPEX** (€):

| Partida | Fórmula |
|---|---|
| Edificio e instalaciones | `P · coste_mw_base · f_tier · f_pend · f_sism` |
| Conexión eléctrica | si P < 10 MW: `coste_distribución` (fijo); si P ≥ 10 MW: `coste_posición + dist_220kV · €/km + [P ≥ 100 MW y dist_400kV > 40 km] · sobrecoste_sin_400kV` |
| Suelo (solo compra) | `m²_parcela · precio_suelo_urbano · factor_industrial` |
| Equipos TI (opcional) | `servidores · coste_servidor + racks · coste_rack` |
| Fotovoltaica propia | `MWp · capex_€/MWp` |

Criterio de la conexión (D174): por debajo de 10 MW el CPD se conecta a la red de distribución con un coste fijo (1,5 M€, aproximado) que no depende de la distancia a ninguna subestación, de modo que el preset edge ya no la paga. Desde 10 MW se paga la posición y la línea hasta la subestación de ≥ 220 kV más cercana. Si además la potencia es grande (≥ 100 MW) se espera una conexión a 400 kV: si no hay una a menos de 40 km se suma el coste de una subestación de transformación 400/220 kV. No se cambia la distancia usada: el sobrecoste fijo evita que Canarias, sin 400 kV, dispare la línea a 1.400 km.

**OPEX anual** (€, año `t`):

| Partida | Fórmula |
|---|---|
| Energía | `P · u · PUE · h · (precio_t + peajes) − MWh_FV · precio_t` |
| Agua | `P · u · h · WUE · precio_agua` (MWh de TI por L/kWh dan m³) |
| Personal | `FTE · salario_medio_municipio · factor_coste_empresa` |
| Mantenimiento | `% · CAPEX_edificio` |
| Otros (seguros e impuestos) | `% · CAPEX_total` |
| Alquiler (solo alquiler) | `m²_parcela · precio_suelo · factor_industrial · rentabilidad · (1 + IPC)^(t−1)` |

`MWh_FV = mín(MWp · horas equivalentes, consumo total)`: la fotovoltaica no vende excedentes. `precio_t` es el de M3 del año `t`; los peajes y cargos son constantes.

**Totales por municipio**: `coste_total_vida_util = CAPEX + Σ OPEX_t` (sin descontar) y `coste_total_vida_util_descontado` con la tasa de config (CAPEX en el año 0 y OPEX del año `t` dividido entre `(1+r)^t`).

**Rango**: el escenario *bajo* usa `precio_bajo` de M3 y el coste/MW optimista (×0,85); el *alto*, `precio_alto` y el pesimista (×1,20). Las columnas llevan el sufijo `_bajo` y `_alto`; la columna sin sufijo es la central.

**CO2**: `co2_t_anio = (consumo − FV) · factor_emisión_municipio` (consumo de red). El factor es el nacional corregido por la cuota renovable de la CCAA: `nacional · [(1 − w) + w · (1 − r/100) / (1 − r_nac/100)]` con `w = 0,5`. Con la renovable nacional da el factor nacional; es una corrección simple, porque la red está interconectada.

**ROI y payback** (solo con `ingreso_eur_kw_mes`): ingreso anual = `P · 1.000 · ingreso · 12 · u`. `roi = (ingreso · vida − coste_total_vida_util) / CAPEX`; `payback_anios` es el año (con interpolación lineal) en que el flujo acumulado `ingreso − OPEX_t` iguala al CAPEX, y es `NaN` si no ocurre dentro de la vida útil.

**Serie de OPEX**: `serie_opex()` devuelve el formato largo (`cod_ine`, `anio`, una columna por partida y `opex_total`), que es el que escribe `costes_<preset>_serie_opex.parquet`.

## Escenario de crisis

`ParametrosCPD(escenario_crisis=True)` (D175) sustituye los **2 primeros años** de la serie de precios por un precio tipo 2022 (`energia.precio_crisis_eur_mwh` = 167,5 €/MWh, media anual del spot de 2022 según Red Eléctrica de España; `energia.anios_crisis` = 2) **en los tres escenarios** bajo, central y alto. Los años siguientes no cambian, y si la vida útil es de un año solo se sustituye ese. Sin el campo (por defecto `False`) el resultado es idéntico al del modelo base.

Efecto en el OPEX del año 1 mediano: hyperscale pasa de 111,7 M€ a 193,3 M€ (+73,0 %), porque la energía pesa el 73 % del OPEX y el precio de crisis duplica con creces el de la previsión de M3 en 2027 (74,4 €/MWh). En edge el incremento es del 71,8 % y en empresa del 73,9 %. El CAPEX no cambia.

## Ajustes por municipio

- **PUE real** = PUE base de la refrigeración + sensibilidad · (`temp_media_anual` − 15 °C), acotado entre 1,05 y 2,0. Si el usuario da `pue_objetivo`, sustituye al PUE base y el ajuste climático se sigue aplicando. No se añade un recargo por `dias_calor`: está muy correlacionado con la temperatura media y duplicaría el efecto (ver bitácora).
- **WUE real** = base + sensibilidad · máx(T − 15 °C, 0) para evaporativa y adiabática; 0 para aire e inmersión.
- **Factor de pendiente** por tramos de `pendiente_media_pct` (movimiento de tierras y cimentación): 1,00 / 1,03 / 1,07 / 1,12 / 1,20 desde 0 / 5 / 10 / 15 / 25 %.
- **Factor sísmico** por tramos de `sismicidad_ab_g` de la NCSE-02 (coherente con D125 y D130, límite superior excluido): 1,00 / 1,01 / 1,03 / 1,05 / 1,08 desde 0 / 0,04 / 0,08 / 0,12 / 0,16 g.
- **Suelo**: `precio_suelo_urbano · factor_industrial` (0,5), porque un CPD se ubica en suelo industrial, más barato que el urbano.

## Avisos de encaje

`avisos_encaje()` devuelve, por municipio, una lista de textos (vacía si no hay). Los umbrales están en `config/costes.yaml`:

| Aviso | Condición |
|---|---|
| conexión eléctrica costosa | P ≥ 50 MW y subestación de ≥ 220 kV a más de 30 km |
| subestación de 400 kV lejana | P ≥ 50 MW y subestación de 400 kV a más de 40 km |
| riesgo hídrico | refrigeración evaporativa o adiabática y `estres_hidrico_score` ≥ 4 |
| refuerzo sísmico | `sismicidad_ab_g` ≥ 0,16 g |

La tabla gold los guarda en la columna `avisos`, separados por «; ».

## Supuestos

Todos viven en `config/costes.yaml` con su unidad, fuente, año y la marca `aproximado`. Las fuentes son **tipos de fuente** (índices de consultoras, Uptime Institute, estadísticas oficiales) y no citan cifras exactas de un documento concreto: no se han podido comprobar en esta sesión sin red, así que los valores marcados `aproximado: true` son órdenes de magnitud y se deben contrastar antes de usarlos en una decisión real.

| Supuesto | Valor | Unidad | Fuente | Año | Aprox. |
|---|---|---|---|---|---|
| `general.horas_anio` | 8.760 | h/año | Calendario (365 días por 24 horas) | 2026 | no |
| `general.tasa_descuento` | 0,05 | fracción anual | Tasa de descuento real típica de infraestructuras de larga vida (referencia de consultoras financieras) | 2025 | sí |
| `general.ipc_anual` | 0,02 | fracción anual | Objetivo de inflación del BCE (2 %) como supuesto de largo plazo | 2025 | no |
| `ratios.parcela_m2_por_mw` | 2.500 | m² de parcela por MW de TI | Campus de CPD de colocación e hiperescala publicados por operadores (orden de magnitud), con zonas de seguridad y subestación propia | 2024 | sí |
| `ratios.edificio_m2_por_mw` | 1.000 | m² construidos por MW de TI | Densidad típica de sala y planta técnica en CPD modernos (orden de magnitud) | 2024 | sí |
| `ratios.kw_por_rack` | aire: 8, evaporativa: 10, adiabatica: 10, inmersion: 40 | kW de TI por rack | Encuestas de densidad de rack del sector (Uptime Institute y operadores); inmersión admite densidades mucho mayores | 2024 | sí |
| `ratios.servidores_por_rack` | 16 | servidores por rack | Rack de 42U con servidores de 2U de uso general (supuesto de ingeniería) | 2024 | sí |
| `ratios.fte_por_mw` | 1,0 | personas equivalentes a jornada completa por MW de TI | Plantillas de operación de CPD de colocación (24x7, seguridad y mantenimiento), con economías de escala | 2024 | sí |
| `ratios.fte_minimo` | 2 | personas equivalentes a jornada completa | Dotación mínima de un CPD pequeño (supuesto de ingeniería) | 2024 | sí |
| `refrigeracion.temperatura_referencia_c` | 15 | °C | Temperatura media anual cercana a la mediana de los municipios; el PUE base se define a esta temperatura | 2025 | sí |
| `refrigeracion.pue_minimo` | 1,05 | adimensional | Límite inferior práctico del PUE (inmersión y free cooling en climas fríos) | 2024 | sí |
| `refrigeracion.pue_maximo` | 2,0 | adimensional | Techo razonable para instalaciones de refrigeración por aire en climas cálidos | 2024 | sí |
| `refrigeracion.tipos` | por tipo (ver config) | PUE adimensional, sensibilidad en PUE por °C, WUE en L/kWh de TI, sensibilidad en L/kWh por °C | Encuestas anuales de PUE de Uptime Institute (media de la industria cerca de 1,5-1,6; hiperescala cerca de 1,1-1,3) e informes de WUE del sector (The Green Grid, operadores) | 2024 | sí |
| `capex.coste_mw_base_eur` | 8.000.000 | € por MW de TI (Tier III, terreno llano, sin riesgo sísmico) | Índices de coste de construcción de CPD de consultoras inmobiliarias y de ingeniería (orden de 7-12 M€/MW en Europa) | 2024 | sí |
| `capex.factor_tier` | I: 0.65, II: 0.8, III: 1.0, IV: 1.35 | factor sobre el coste base | Uptime Institute (niveles Tier) y comparativas de coste por nivel de redundancia de consultoras; relación aproximada | 2024 | sí |
| `capex.factor_pendiente` | tramos 0→1.0, 5→1.03, 10→1.07, 15→1.12, 25→1.2 | factor sobre el coste de edificio según la pendiente media (%) | Sobrecoste de movimiento de tierras y cimentación en parcelas con pendiente (supuesto de ingeniería civil) | 2024 | sí |
| `capex.factor_sismico` | tramos 0.0→1.0, 0.04→1.01, 0.08→1.03, 0.12→1.05, 0.16→1.08 | factor sobre el coste de edificio según la aceleración sísmica básica (g) | Tramos de aceleración de la norma NCSE-02 (coherentes con D125 y D130); sobrecoste de refuerzo estructural supuesto | 2024 | sí |
| `capex.factor_optimista` | 0,85 | factor sobre el coste por MW | Dispersión de los índices de coste de consultoras (escenario bajo) | 2024 | sí |
| `capex.factor_pesimista` | 1,2 | factor sobre el coste por MW | Dispersión de los índices de coste de consultoras (escenario alto) | 2024 | sí |
| `conexion.coste_posicion_eur` | 3.000.000 | € por posición de conexión en la subestación | Costes unitarios de instalaciones de transporte de red (referencia de la regulación de retribución de transporte, orden de magnitud) | 2024 | sí |
| `conexion.coste_linea_eur_km` | 600.000 | € por km de línea de ≥ 220 kV | Costes unitarios de línea aérea de 220 kV en la regulación de retribución del transporte eléctrico (orden de magnitud) | 2024 | sí |
| `conexion.umbral_potencia_400kv_mw` | 100 | MW de TI a partir de los cuales se espera una subestación de 400 kV | Criterio de ingeniería de conexión de grandes consumos (por encima de unos 100 MW se recurre a 400 kV) | 2024 | sí |
| `conexion.radio_400kv_km` | 40 | km | Distancia a partir de la cual no se considera una subestación de 400 kV cercana (supuesto) | 2024 | sí |
| `conexion.sobrecoste_sin_400kv_eur` | 25.000.000 | € de subestación de transformación y refuerzo de red | Subestación de transformación 400/220 kV con dos transformadores (orden de magnitud, costes unitarios de transporte) | 2024 | sí |
| `conexion.potencia_distribucion_mw` | 10 | MW de TI por debajo de los cuales se conecta a la red de distribución (D174) | Decisión del usuario en el Gate 3; la red de distribución en media tensión admite cargas de pocos MW | 2026 | sí |
| `conexion.coste_distribucion_eur` | 1.500.000 | € de conexión a la red de distribución (línea de media tensión y centro de seccionamiento), fijo e independiente de la distancia a 220 kV | Costes unitarios de instalaciones de distribución (regulación de retribución de la distribución, orden de magnitud) | 2024 | sí |
| `suelo.factor_industrial` | 0,5 | factor sobre el precio de suelo urbano | El suelo industrial suele valer entre un tercio y la mitad del residencial (estadística de valor de suelo del Ministerio de Transportes y mercado, orden de magnitud) | 2024 | sí |
| `suelo.rentabilidad_alquiler` | 0,06 | fracción anual del precio de compra | Rentabilidad bruta típica de alquiler de suelo e inmuebles industriales (informes de mercado inmobiliario) | 2024 | sí |
| `equipos_ti.coste_servidor_eur` | 9.000 | € por servidor | Precio de lista medio de un servidor de uso general de 2U (orden de magnitud) | 2024 | sí |
| `equipos_ti.coste_rack_eur` | 6.000 | € por rack (armario, PDU y cableado) | Precio de rack con distribución eléctrica y cableado estructurado (orden de magnitud) | 2024 | sí |
| `fotovoltaica.horas_equivalentes_h` | 1.700 | kWh por kWp y año | Producción media de una planta fotovoltaica fija en la península ibérica (PVGIS, orden de magnitud nacional) | 2024 | sí |
| `fotovoltaica.capex_eur_mwp` | 650.000 | € por MWp instalado | Coste de plantas fotovoltaicas a escala de servicios públicos (IRENA e IDAE, orden de magnitud) | 2024 | sí |
| `energia.peajes_cargos_eur_mwh` | 18 | €/MWh | Peajes de transporte y distribución y cargos del sistema para grandes consumidores en alta tensión (CNMC, orden de magnitud) | 2025 | sí |
| `energia.precio_plano_eur_mwh` | central: 70, bajo: 50, alto: 95 | €/MWh | Reserva si falta la previsión de M3. Media del mercado mayorista diario en España en los últimos años (OMIE, orden de magnitud) | 2025 | sí |
| `energia.anio_inicio_plano` | 2.027 | año | Primer año de la previsión de M3 | 2026 | no |
| `energia.anios_plano` | 15 | años | Horizonte de la previsión de M3 | 2026 | no |
| `energia.precio_crisis_eur_mwh` | 167,5 | €/MWh | Media anual del precio spot de 2022 según Red Eléctrica de España (escenario de crisis, D175) | 2022 | no |
| `energia.anios_crisis` | 2 | años iniciales de la serie con el precio de crisis | Decisión del usuario en el Gate 3 (D175) | 2026 | sí |
| `opex.mantenimiento_pct_capex` | 0,02 | fracción anual del CAPEX de edificio e instalaciones | Costes de mantenimiento de instalaciones técnicas (2-4 % anual en CPD; informes de operadores y consultoras) | 2024 | sí |
| `opex.otros_pct_capex` | 0,01 | fracción anual del CAPEX total (seguros e impuestos) | Primas de seguro de infraestructura crítica e IBI y tasas locales (orden de magnitud) | 2024 | sí |
| `opex.factor_coste_empresa` | 1,32 | factor sobre el salario bruto | Cotización de la empresa a la Seguridad Social (cerca del 30 %) más otros costes laborales (Ministerio de Seguridad Social y encuesta de coste laboral del INE) | 2025 | sí |
| `emisiones.factor_nacional_t_mwh` | 0,12 | t de CO2 por MWh de consumo de red | Factor de emisión del mix eléctrico peninsular (Red Eléctrica de España y CNMC, orden de magnitud 2023-2024) | 2024 | sí |
| `emisiones.pct_renovable_nacional` | 50 | % de generación renovable | Cuota renovable de la generación eléctrica nacional (Red Eléctrica de España, orden de magnitud) | 2024 | sí |
| `emisiones.peso_local` | 0,5 | fracción (0 = solo mix nacional, 1 = solo mix de la comunidad) | Supuesto: la red está interconectada, así que el mix local solo influye en parte | 2026 | sí |
| `avisos.potencia_conexion_costosa_mw` | 50 | MW de TI | Umbral de decisión del proyecto | 2026 | sí |
| `avisos.distancia_conexion_costosa_km` | 30 | km a subestación de ≥ 220 kV | Umbral de decisión del proyecto | 2026 | sí |
| `avisos.estres_hidrico_riesgo` | 4 | puntuación 0-5 de estrés hídrico | Escala de estrés hídrico del WRI Aqueduct (4 = alto) | 2026 | no |
| `avisos.potencia_400kv_mw` | 50 | MW de TI a partir de los cuales se avisa si la subestación de 400 kV está lejos (D174) | Decisión del usuario en el Gate 3 | 2026 | sí |
| `avisos.distancia_400kv_km` | 40 | km a la subestación de 400 kV | Decisión del usuario en el Gate 3 | 2026 | sí |
| `avisos.sismicidad_refuerzo_g` | 0,16 | g | Último tramo de la NCSE-02 usado en D125 y D130 | 2026 | no |

## Calibración

No hay entrenamiento (D06). La «calibración» consiste en elegir valores de referencia del sector y comprobar que el resultado cae en un orden de magnitud plausible:

- **CAPEX hyperscale (100 MW)**: los proyectos de CPD anunciados en España suelen citarse en el orden de 600-1.200 M€. El CAPEX central del preset sale en **870,2 M€** (mediana de los municipios; mínimo 810,1 M€ en Santas Martas y máximo 1.125,7 M€ en Frigiliana), dentro del rango en los tres casos. El escenario alto (coste/MW ×1,20) sube la mediana a 1.035,0 M€ y el máximo a 1.333,1 M€, por encima de 1.200 M€; el bajo la deja en 745,6 M€.
- **PUE**: la mediana nacional sale en 1,50 con aire (de 1,32 a 1,62) y 1,25 con evaporativa (de 1,16 a 1,31), coherente con las encuestas del sector (media de industria 1,5-1,6; hiperescala 1,1-1,3).
- Los tests (`tests/costes/test_m2_*.py`) comprueban cada partida con casos calculados a mano sobre una configuración de números redondos, la monotonicidad (más MW, más calor, más pendiente) y el orden bajo ≤ central ≤ alto.
- **Rendimiento (T18)**: los 8.131 municipios, incluidos los avisos, se calculan en menos de 1 s (el test lo mide con `time.perf_counter`; medido en esta máquina: 18 ms).

## Resultados

Un CPD de ejemplo por preset en terreno comprado, sin fotovoltaica ni ingreso, con la previsión de M3 (`prevision_precio_electrico.parquet`). Importes en M€.

| Preset | MW | CAPEX mediano | CAPEX mín. - máx. | CAPEX central, rango bajo - alto (mediana) | OPEX año 1 mediano | OPEX año 1 mín. - máx. | Coste vida útil mediano | CO2 mediano (t/año) |
|---|---|---|---|---|---|---|---|---|
| edge | 1 | 8,3 | 8,0 - 10,1 | 7,3 - 9,6 | 1,02 | 0,96 - 1,11 | 21,8 | 781 |
| empresa | 10 | 99,1 | 84,1 - 232,8 | 86,4 - 116,0 | 11,56 | 10,88 - 13,38 | 250,9 | 9.112 |
| hyperscale | 100 | 870,2 | 810,1 - 1.125,7 | 745,6 - 1.035,0 | 111,72 | 106,85 - 121,17 | 2.337,5 | 86.297 |

![Desglose de CAPEX y OPEX por MW y distribución del CAPEX hyperscale](../img/m2_capex_opex.png)

Municipios extremos (por CAPEX central):

| Preset | CAPEX mínimo (M€) | CAPEX máximo (M€) |
|---|---|---|
| edge | Algadefe (8,0) | Alcaucín (10,1) |
| empresa | Cogollos (84,1) | Haría (232,8) |
| hyperscale | Santas Martas (810,1) | Frigiliana (1.125,7) |

Lectura:

- En hyperscale el edificio supone el 97 % del CAPEX mediano; la conexión y el suelo suman solo el 3 %. El territorio mueve el CAPEX sobre todo por los factores de pendiente y sismo y por la distancia a la subestación.
- La energía es el 73 % del OPEX del año 1 en hyperscale; el agua, solo el 1,2 %: con 1,09 €/m³ el coste del agua es marginal, así que el estrés hídrico se refleja en el aviso de riesgo y en M1, no en el OPEX.
- Avisos hyperscale: 1615 municipios con conexión costosa, 3358 con riesgo hídrico y 131 con refuerzo sísmico.
- En edge la conexión ya no domina: pasa de unos 12,7 M€ a 1,5 M€ y el CAPEX mediano de 19,6 a 8,3 M€ (rango 8,0 - 10,1 M€, sin los máximos de Canarias de antes).
- En hyperscale 2307 municipios reciben el aviso de 400 kV lejana.
- El OPEX varía poco entre municipios (la energía domina y el precio es el mismo para todos); el CAPEX varía más por conexión y obra.

## Limitaciones

- **Valores aproximados**: la mayoría de supuestos son órdenes de magnitud de tipos de fuente, sin cifra comprobada (columna «Aprox.»). El rango bajo/central/alto cubre solo la incertidumbre del coste por MW y del precio eléctrico, no la de los demás supuestos.
- **Sin economías de escala**: el coste por MW es el mismo para 1 MW que para 100 MW, y la plantilla escala linealmente por encima del mínimo.
- **Conexión de distribución**: el coste fijo de 1,5 M€ para P < 10 MW es una cifra única y aproximada; no distingue municipios ni tensión de conexión. El salto en 10 MW es discontinuo: con 9,9 MW se paga 1,5 M€ y con 10 MW, 3 M€ más la línea.
- **Precio nominal sin IPC salvo en el alquiler**: salarios, agua y peajes se mantienen constantes; solo el alquiler sube con el IPC. El precio de M3 se toma tal como viene.
- **Agua constante**: un precio nacional único (1,09 €/m³, D103) y sin escasez local.
- **Fotovoltaica simplificada**: horas equivalentes únicas para toda España, sin degradación, sin venta de excedentes y sin ahorro de peajes. Se ha añadido su CAPEX, que el encargo no listaba, porque de otro modo la energía propia sería gratis.
- **Emisiones**: corrección lineal y simple del mix nacional con la cuota renovable de la CCAA (`pct_renovable` tiene solo 19 valores distintos).
- **Temperatura**: PUE y WUE dependen de la temperatura media anual de la estación AEMET más cercana, no de la temperatura de bulbo húmedo ni de las horas de free cooling.
- **Ingresos**: constantes y proporcionales al uso; no hay ocupación progresiva ni impuestos de sociedades.

## Decisiones relacionadas

Ver la [bitácora](../bitacora.md): D06 (sin ML), D07 (compra o alquiler), D08 (presets), D103 (precio de agua), D125 y D130 (tramos sísmicos), D174 (conexión por potencia) y D175 (escenario de crisis).
