# M1 · Nota territorial

## Objetivo

Dar a cada uno de los 8.131 municipios españoles una **nota de viabilidad de 1 a 10** para instalar un CPD, desglosada en 10 dimensiones (energía, renovables, agua, clima, conectividad, latencia, sismicidad, logística, talento y terreno). La nota sirve para ordenar municipios y para explicar por qué uno sale mejor que otro: cada nota global se puede descomponer en las de sus dimensiones y, dentro de ellas, en las de sus indicadores.

No predice costes (eso es [M2](m2-capex-opex.md)) ni dice si un CPD sería rentable: mide **qué tan favorables son las condiciones del territorio** con los datos públicos disponibles.

- Código: `src/p3_planificacion_cpd/scoring/` (`parametros.py`, `calculo.py`, `diagnostico.py`, `ejecutar.py`).
- Configuración: `config/scoring.yaml` (indicadores, sentidos, pesos internos y tramos sísmicos) y `config/pesos.yaml` (pesos entre dimensiones).
- Ejecución: `uv run python -m p3_planificacion_cpd.scoring`.
- Salidas: `data/gold/nota_municipios.parquet`, `data/gold/nota_dimensiones.parquet` y `reports/metricas/m1_nota_territorial.json`.

## Decisión del modelo

Se usa un **índice multicriterio por percentiles**: cada indicador se convierte en una nota 1-10 según su posición en el ranking de los 8.131 municipios; la nota de una dimensión es la media ponderada de sus indicadores y la nota global es la media ponderada de las 10 dimensiones.

| Alternativa | ¿Elegida? | Motivo |
|---|---|---|
| **Percentiles** (`nota = 1 + 9 · rango_percentil`) | Sí | Fácil de explicar («este municipio está mejor que el 90 % en este indicador»), robusta a valores extremos y no necesita fijar mínimos ni máximos. Pone en la misma escala indicadores con unidades distintas (km, %, °C, habitantes). |
| Min-max (`(x - mín) / (máx - mín)`) | No | Un solo valor extremo comprime al resto: con distancias a un IXP de hasta 1.928 km (Canarias), casi toda la península quedaría entre 8 y 10. Depende de dos valores. |
| Z-score | No | Supone una distribución parecida a la normal y la mayoría de los indicadores son muy asimétricos (distancias, población en 50 km, suelo industrial). No tiene límites 1-10 sin recortar. |
| AHP (comparaciones por pares) | No | Exige un panel de expertos que no existe en el proyecto; los pesos que saldrían serían una opinión no verificable. Los pesos entre dimensiones los aprobó el usuario en el Gate 2 (D152) y el dashboard permite cambiarlos. |
| ML supervisado (predecir «viabilidad») | No | No hay una etiqueta real de viabilidad: solo se conocen 33 municipios con CPD de PeeringDB, que son una muestra sesgada hacia las grandes ciudades y no dicen si el sitio era bueno. Entrenar con ellos mediría «parecido a donde ya hay CPD». Ese contraste se hace aparte en [M4](m4-validacion.md). |

Dos decisiones del usuario completan el método:

- **Sismicidad por tramos de la NCSE-02** y no por percentiles (D125): el 68 % de los municipios vale 0 g y por percentiles empatarían.
- **Terreno = 70 % terreno llano + 30 % suelo industrial** (D124): el suelo industrial de OpenStreetMap solo existe en 3.991 municipios y su ausencia suele ser falta de mapeo, por eso pesa menos.

## Datos de entrada

La capa silver `data/silver/indicadores.parquet`: una fila por `cod_ine` (8.131 filas) y sin duplicados. Los indicadores usados son 20, en 10 dimensiones:

| Dimensión | Indicador | Sentido | Peso interno |
|---|---|---|---|
| Energía | `dist_subestacion_220kv_km` | menor es mejor | 0,6 |
| Energía | `dist_subestacion_400kv_km` | menor es mejor | 0,4 |
| Renovables | `pct_renovable` (por CCAA) | mayor es mejor | 1,0 |
| Agua | `estres_hidrico_score` | menor es mejor | 0,7 |
| Agua | `estres_hidrico_2050` | menor es mejor | 0,3 |
| Clima | `temp_media_anual` | menor es mejor | 0,5 |
| Clima | `dias_calor` | menor es mejor | 0,3 |
| Clima | `temp_max_abs` | menor es mejor | 0,2 |
| Conectividad | `cobertura_ftth` | mayor es mejor | 0,5 |
| Conectividad | `cobertura_1gbps` | mayor es mejor | 0,5 |
| Latencia | `dist_ixp_km` | menor es mejor | 1,0 |
| Sismicidad | `sismicidad_ab_g` | tramos NCSE-02 | 1,0 |
| Logística | `dist_autopista_km` | menor es mejor | 0,5 |
| Logística | `dist_aeropuerto_km` | menor es mejor | 0,3 |
| Logística | `dist_puerto_km` | menor es mejor | 0,2 |
| Talento | `poblacion_50km` | mayor es mejor | 0,6 |
| Talento | `pct_estudios_superiores` (por CCAA) | mayor es mejor | 0,2 |
| Talento | `crecimiento_10a_pct` | mayor es mejor | 0,2 |
| Terreno | `pct_terreno_llano` | mayor es mejor | 0,7 |
| Terreno | `pct_suelo_industrial` | mayor es mejor | 0,3 |

Solo `crecimiento_10a_pct` tiene nulos (14 municipios creados o fusionados desde 2015); el resto está completo. Los datos de silver y sus límites se describen en [Datos](../datos.md).

## Entrenamiento o calibración

**No hay entrenamiento**: el modelo no ajusta ningún parámetro a los datos. Es una calibración por percentiles y reglas fijas, así que no hay partición entrenamiento/prueba ni semilla (el resultado es determinista).

- **Partición / validación:** no aplica. Los percentiles se calculan sobre los 8.131 municipios a la vez; no hay variable objetivo con la que validar. La verificación (abajo) contrasta la nota con hechos conocidos, pero no se ha usado para ajustar nada.
- **Hiperparámetros:** ninguno aprendido. Los parámetros de diseño están en `config/scoring.yaml`.
- **Métricas:** no hay métrica de error; se reportan comprobaciones de coherencia (ver «Resultados»).

### Cálculo

1. **Nota de un indicador por percentil.** `nota = 1 + 9 · rango_percentil`, con `rank(method="average", pct=True)`: los empates reciben el rango promedio. Para «menor es mejor» el orden se invierte, de modo que el municipio con el valor más bajo recibe 10. La nota mínima es `1 + 9/N` (≈ 1,001) y la máxima 10.
2. **Sismicidad por tramos** sobre `sismicidad_ab_g` (límite superior excluido): `< 0,04` → 10; `[0,04 - 0,08)` → 8; `[0,08 - 0,12)` → 6; `[0,12 - 0,16)` → 4; `≥ 0,16` → 2.
3. **Dato ausente.** Un indicador sin dato recibe la nota neutra 5,5 (punto medio de la escala) y se cuenta en `n_indicadores_neutros`. Hoy solo afecta a 14 municipios y a `crecimiento_10a_pct`.
4. **Nota de dimensión** = media ponderada de las notas de sus indicadores con los pesos internos de la tabla (se normalizan, no hace falta que sumen 1).
5. **Nota global** = media ponderada de las 10 notas de dimensión con `config/pesos.yaml` (perfil «CPD grande», D152; ver la tabla de pesos más abajo). Un peso 0 anula una dimensión.
6. **Publicación.** Las notas de dimensión y global se redondean a 1 decimal y se acotan a [1, 10]. El `ranking` (1 = mejor) se calcula con la nota global **sin redondear**, por eso no hay empates (con la nota redondeada solo hay 51 valores distintos con los pesos actuales).

El cálculo está separado en dos pasos: `preparar_notas` (percentiles y tramos, la parte costosa, una sola vez) y `aplicar_pesos` (combinación con los pesos de dimensión que se quiera, barata). El dashboard puede cambiar los pesos sin recalcular percentiles. `data/gold/nota_dimensiones.parquet` guarda las notas de dimensión sin redondear para ese fin.

### Motivo de los pesos

- **Entre dimensiones: perfil «CPD grande»** (D152, aprobado en el Gate 2). Sustituye a los pesos iguales de D03 (0,10 cada una). Prioriza lo que decide un CPD de gran capacidad (energía, agua, terreno y clima) y reduce lo urbano: logística y talento están correlacionadas (0,72) y, con pesos iguales, juntas sumaban más de 2/10 de la nota. El dashboard permite cambiarlos.
- **Dentro de energía:** 220 kV pesa más (0,6) que 400 kV (0,4), porque se asume que un CPD se conecta normalmente a una subestación de 220 kV o menos y que la de 400 kV solo indica cercanía a la red troncal. Las distancias están sobreestimadas donde OSM no etiqueta el voltaje (D85).
- **Dentro de agua:** el estrés actual pesa 0,7 y el de 2050 0,3: el primero es lo observado y el segundo un escenario.
- **Dentro de clima:** la temperatura media (0,5) determina las horas de refrigeración libre; los días de calor (0,3) y la máxima absoluta (0,2) miden los picos.
- **Dentro de conectividad:** FTTH y 1 Gbps pesan igual (0,5), porque miden la misma infraestructura desde dos umbrales.
- **Dentro de logística:** autopista (0,5) para equipos y personal, aeropuerto (0,3) y puerto (0,2) como acceso a piezas y cables submarinos.
- **Dentro de talento:** la población en 50 km (0,6) es el mercado laboral accesible; estudios superiores y crecimiento pesan 0,2 cada uno.
- **Dentro de terreno:** 0,7 y 0,3, decisión del usuario (D124).

Pesos entre dimensiones (`config/pesos.yaml`), frente a los pesos iguales de D03:

| Dimensión | Peso actual | Peso anterior (D03) |
|---|---|---|
| Energía | 0,18 | 0,10 |
| Renovables | 0,10 | 0,10 |
| Agua | 0,14 | 0,10 |
| Clima | 0,12 | 0,10 |
| Conectividad | 0,08 | 0,10 |
| Latencia | 0,08 | 0,10 |
| Sismicidad | 0,06 | 0,10 |
| Logística | 0,06 | 0,10 |
| Talento | 0,06 | 0,10 |
| Terreno | 0,12 | 0,10 |
| **Suma** | **1,00** | **1,00** |

Los pesos se normalizan al combinar, así que no hace falta que sumen 1, pero el perfil aprobado suma exactamente 1.

Estos pesos internos son criterio de diseño, no resultado de ningún ajuste. No se han optimizado con los datos.

### Tramos sísmicos (NCSE-02)

La norma de construcción sismorresistente NCSE-02 (anejo 1) da la aceleración sísmica básica `ab` de cada municipio en múltiplos de g. Se puntúa por los tramos de la tabla: por debajo de 0,04 g la norma no exige, en construcciones de importancia normal, considerar la acción sísmica y la nota es 10; cada 0,04 g más resta 2 puntos hasta el mínimo de 2 con `ab ≥ 0,16 g`. Es una escala lineal por tramos elegida por el usuario (D125). Reparto actual de los municipios: 5.523 en el tramo de 10, 1.886 en el de 8, 372 en el de 6, 219 en el de 4 y 131 en el de 2.

## Resultados

Cifras reales de la ejecución sobre los 8.131 municipios (`reports/metricas/m1_nota_territorial.json`).

### Distribución

| Nota | Mínimo | Cuartil 1 | Mediana | Cuartil 3 | Máximo | Media |
|---|---|---|---|---|---|---|
| Energía | 1,0 | 3,6 | 5,5 | 7,4 | 10,0 | 5,50 |
| Renovables | 1,0 | 3,3 | 5,7 | 8,8 | 8,8 | 5,51 |
| Agua | 2,2 | 3,1 | 5,2 | 7,5 | 10,0 | 5,49 |
| Clima | 1,1 | 3,5 | 5,6 | 7,6 | 10,0 | 5,50 |
| Conectividad | 1,4 | 3,4 | 5,5 | 7,6 | 9,9 | 5,50 |
| Latencia | 1,0 | 3,3 | 5,5 | 7,8 | 10,0 | 5,50 |
| Sismicidad | 2,0 | 8,0 | 10,0 | 10,0 | 10,0 | 9,06 |
| Logística | 1,5 | 3,9 | 5,5 | 7,1 | 9,9 | 5,50 |
| Talento | 1,2 | 3,8 | 5,4 | 7,2 | 9,9 | 5,50 |
| Terreno | 1,7 | 3,8 | 5,5 | 7,1 | 9,9 | 5,50 |
| Global | 2,9 | 5,2 | 5,8 | 6,3 | 7,9 | 5,71 |

La nota global se concentra en torno a 5,8 (cuartiles 5,2 y 6,3) y va de 2,9 a 7,9: promediar 10 dimensiones comprime los extremos y nadie saca un 10. Para interpretar un municipio importa más su **posición en el ranking** y sus notas por dimensión que el valor absoluto. Los percentiles dan media 5,5 por construcción; la sismicidad es la excepción (media 9,06) porque la mayoría del país está en el tramo de menor riesgo. Renovables llega solo a 8,8 y agua a un mínimo de 2,2 porque son datos regionales o por cuenca con muchos empates (ver «Limitaciones»).

### Los 20 mejores municipios

Columnas: nota global (G) y notas por dimensión (Ene = energía, Ren = renovables, Agu = agua, Cli = clima, Con = conectividad, Lat = latencia, Sis = sismicidad, Log = logística, Tal = talento, Ter = terreno).

| # | Municipio | Provincia | G | Ene | Ren | Agu | Cli | Con | Lat | Sis | Log | Tal | Ter |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | El Prat de Llobregat | Barcelona | 7,9 | 9,8 | 1,9 | 7,5 | 5,6 | 9,6 | 10,0 | 8,0 | 8,6 | 9,1 | 9,7 |
| 2 | Cornellà de Llobregat | Barcelona | 7,9 | 9,7 | 1,9 | 7,5 | 5,6 | 9,7 | 10,0 | 8,0 | 9,2 | 9,2 | 8,8 |
| 3 | Sant Joan Despí | Barcelona | 7,8 | 9,6 | 1,9 | 7,5 | 5,6 | 9,5 | 10,0 | 8,0 | 9,4 | 9,2 | 8,7 |
| 4 | Sant Boi de Llobregat | Barcelona | 7,8 | 9,9 | 1,9 | 7,5 | 5,6 | 9,5 | 10,0 | 8,0 | 9,3 | 9,1 | 8,2 |
| 5 | Abrera | Barcelona | 7,8 | 9,8 | 1,9 | 7,5 | 7,6 | 9,7 | 9,8 | 8,0 | 8,9 | 9,3 | 6,6 |
| 6 | Alfafar | València | 7,8 | 9,1 | 2,7 | 7,4 | 5,6 | 9,7 | 9,9 | 8,0 | 8,9 | 8,0 | 9,7 |
| 7 | Villalbilla de Burgos | Burgos | 7,8 | 9,8 | 8,8 | 5,0 | 8,5 | 8,0 | 4,9 | 10,0 | 8,1 | 5,7 | 8,4 |
| 8 | Alboraia | València | 7,8 | 9,1 | 2,7 | 7,4 | 5,6 | 9,2 | 9,9 | 8,0 | 9,0 | 8,2 | 9,8 |
| 9 | L'Hospitalet de Llobregat | Barcelona | 7,8 | 9,6 | 1,9 | 7,5 | 5,2 | 9,7 | 10,0 | 8,0 | 9,1 | 9,4 | 8,7 |
| 10 | Castellanos de Moriscos | Salamanca | 7,8 | 5,6 | 8,8 | 9,6 | 6,0 | 9,3 | 5,7 | 10,0 | 8,1 | 6,0 | 9,8 |
| 11 | León | León | 7,8 | 9,4 | 8,8 | 4,9 | 8,6 | 9,4 | 3,1 | 10,0 | 9,0 | 5,3 | 8,6 |
| 12 | Grijota | Palencia | 7,8 | 9,7 | 8,8 | 5,0 | 6,8 | 9,1 | 5,3 | 10,0 | 7,1 | 6,9 | 8,7 |
| 13 | Bárcena de Cicero | Cantabria | 7,8 | 9,6 | 7,5 | 8,8 | 7,0 | 8,6 | 2,3 | 10,0 | 8,0 | 8,8 | 6,1 |
| 14 | San Mamés de Burgos | Burgos | 7,8 | 9,9 | 8,8 | 5,0 | 8,5 | 8,1 | 4,9 | 10,0 | 8,2 | 5,6 | 7,7 |
| 15 | El Astillero | Cantabria | 7,7 | 8,6 | 7,5 | 8,8 | 5,9 | 9,7 | 2,3 | 10,0 | 8,8 | 7,1 | 8,2 |
| 16 | Terrassa | Barcelona | 7,7 | 9,3 | 1,9 | 7,5 | 7,6 | 9,5 | 9,7 | 8,0 | 8,8 | 9,3 | 6,7 |
| 17 | Burgos | Burgos | 7,7 | 9,1 | 8,8 | 5,0 | 8,5 | 9,4 | 4,9 | 10,0 | 8,7 | 5,1 | 7,8 |
| 18 | Villagonzalo Pedernales | Burgos | 7,7 | 9,0 | 8,8 | 5,0 | 8,5 | 8,5 | 5,0 | 10,0 | 8,5 | 5,4 | 8,5 |
| 19 | Meliana | València | 7,7 | 8,5 | 2,7 | 7,4 | 5,6 | 9,6 | 9,9 | 8,0 | 8,8 | 8,0 | 9,8 |
| 20 | Colindres | Cantabria | 7,7 | 8,8 | 7,5 | 8,8 | 7,0 | 8,6 | 2,4 | 10,0 | 8,4 | 8,4 | 6,8 |

El top está dominado por la periferia metropolitana de Barcelona (7 municipios) y Valencia (3), que combina subestaciones cercanas, un IXP próximo, buena cobertura de fibra, logística y suelo llano; sale penalizada sobre todo en renovables (1,9 en Cataluña y 2,7 en Valencia, por el mix eléctrico autonómico). Los otros 10 están en Burgos (4), Cantabria (3), León, Salamanca y Palencia (1 cada uno): tienen renovables de 7,5 u 8,8 y sismicidad de 10,0, pero latencia de 2,3 a 5,7.

### Los 10 peores municipios

| # | Municipio | Provincia | G | Ene | Ren | Agu | Cli | Con | Lat | Sis | Log | Tal | Ter |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8122 | Bayarque | Almería | 3,1 | 3,7 | 4,5 | 2,2 | 1,3 | 3,4 | 2,7 | 4,0 | 4,8 | 4,4 | 1,9 |
| 8123 | Árchez | Málaga | 3,1 | 2,3 | 4,5 | 2,2 | 3,5 | 2,5 | 1,7 | 2,0 | 6,5 | 7,2 | 2,0 |
| 8124 | Hornos | Jaén | 3,1 | 1,2 | 4,5 | 2,2 | 3,4 | 2,4 | 4,7 | 8,0 | 2,8 | 2,6 | 2,9 |
| 8125 | Canillas de Albaida | Málaga | 3,1 | 2,2 | 4,5 | 2,2 | 3,5 | 3,2 | 1,8 | 2,0 | 6,1 | 7,1 | 1,8 |
| 8126 | Somontín | Almería | 3,1 | 3,1 | 4,5 | 2,2 | 1,3 | 2,3 | 3,0 | 4,0 | 4,7 | 4,0 | 3,6 |
| 8127 | Salares | Málaga | 3,1 | 2,5 | 4,5 | 2,2 | 3,5 | 2,3 | 1,8 | 2,0 | 6,1 | 6,8 | 2,0 |
| 8128 | Canillas de Aceituno | Málaga | 3,1 | 3,2 | 4,5 | 2,2 | 1,8 | 2,9 | 1,8 | 2,0 | 6,0 | 7,3 | 1,8 |
| 8129 | Alcaucín | Málaga | 3,0 | 3,2 | 4,5 | 2,2 | 1,8 | 2,7 | 1,8 | 2,0 | 5,5 | 7,6 | 1,9 |
| 8130 | La Iruela | Jaén | 3,0 | 2,0 | 4,5 | 2,2 | 1,7 | 2,8 | 4,0 | 8,0 | 2,9 | 3,9 | 2,2 |
| 8131 | Sedella | Málaga | 2,9 | 2,7 | 4,5 | 2,2 | 1,8 | 2,4 | 1,8 | 2,0 | 6,0 | 6,5 | 2,1 |

Los peores son pueblos de sierra: seis de la provincia de Málaga, dos de Almería y dos de Jaén. Todos tienen agua en su peor nota (2,2) y renovables en 4,5; su clima va de 1,3 a 3,5, su terreno de 1,8 a 3,6 y su conectividad de 2,3 a 3,4.

### Nota media por comunidad autónoma

| CCAA | Nota global media | Mín. | Máx. | Municipios |
|---|---|---|---|---|
| Cantabria | 6,73 | 5,0 | 7,8 | 102 |
| País Vasco | 6,25 | 5,2 | 7,2 | 251 |
| Comunidad de Madrid | 6,13 | 4,4 | 7,4 | 179 |
| Galicia | 6,12 | 4,7 | 7,5 | 313 |
| Comunidad Foral de Navarra | 6,11 | 4,7 | 7,5 | 272 |
| Castilla y León | 6,10 | 4,3 | 7,8 | 2.248 |
| Cataluña | 5,94 | 4,0 | 7,9 | 947 |
| Principado de Asturias | 5,88 | 4,4 | 7,5 | 78 |
| La Rioja | 5,81 | 4,6 | 7,3 | 174 |
| Aragón | 5,72 | 4,2 | 7,5 | 731 |
| Comunitat Valenciana | 5,65 | 3,8 | 7,8 | 542 |
| Castilla-La Mancha | 5,40 | 3,3 | 7,3 | 919 |
| Extremadura | 5,20 | 3,7 | 6,7 | 388 |
| Región de Murcia | 5,03 | 3,8 | 6,4 | 45 |
| Canarias | 4,68 | 3,7 | 6,0 | 88 |
| Ciudad Autónoma de Ceuta | 4,60 | 4,6 | 4,6 | 1 |
| Andalucía | 4,53 | 2,9 | 6,2 | 785 |
| Illes Balears | 4,52 | 3,4 | 5,6 | 67 |
| Ciudad Autónoma de Melilla | 4,40 | 4,4 | 4,4 | 1 |

Canarias y Baleares no tienen IXP y se miden contra el más cercano de la península (D87), lo que penaliza su latencia. Cantabria queda la primera en media; conviene tomarlo con cautela porque su porcentaje de renovables tiene un salto sin explicar entre 2023 y 2025 (D65).

### Posición de los 33 municipios con CPD existentes

Sobre el ranking de 8.131 municipios, el **percentil mediano de los 33 municipios con CPD (PeeringDB) es 92,7** (100 = el mejor; media 79,6):

| Fracción superior del ranking | Municipios con CPD dentro |
|---|---|
| Top 10 % (≤ 813) | 20 de 33 |
| Top 25 % (≤ 2.033) | 21 de 33 |

Por municipio: Sant Boi (puesto 4), Alfafar (6), L'Hospitalet (9), León (11), València (32), Madrid (371, con 18 CPD), Barcelona (375), Alcobendas (420) y Getafe (609) están en el top 10 % (puesto ≤ 813). Los 12 que quedan fuera del top 25 % son Erriberabeitia (2.266), Sevilla (2.665), San Javier (2.841), Torrevieja (3.320), Alcantarilla (3.418), La Rinconada (3.582), Málaga (4.279), Murcia (4.468), Elx (4.624), San Cristóbal de La Laguna (4.856), Palma (5.184) y Arrecife (6.085), casi todos ciudades del sur, del litoral mediterráneo o de Canarias. La nota coincide en lo grueso con dónde están los CPD actuales, pero **no es una validación independiente**: los CPD se concentran en grandes ciudades y tres de las dimensiones (talento, latencia y energía) favorecen justo esas ciudades. La validación contra CPD reales con un modelo de ML es el objeto de [M4](m4-validacion.md).

### Casos concretos

| Municipio | Ranking | G | Ene | Ren | Agu | Cli | Con | Lat | Sis | Log | Tal | Ter |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Madrid (28079) | 371 | 7,1 | 9,8 | 3,3 | 2,2 | 4,1 | 9,5 | 10,0 | 10,0 | 8,0 | 9,7 | 8,3 |
| Barcelona (08019) | 375 | 7,1 | 9,4 | 1,9 | 4,2 | 5,2 | 9,5 | 10,0 | 8,0 | 8,9 | 9,2 | 7,5 |
| Zaragoza (50297) | 88 | 7,5 | 9,0 | 7,0 | 9,1 | 2,8 | 9,1 | 3,7 | 10,0 | 8,4 | 7,7 | 7,8 |
| Talavera de la Reina (45165) | 3.278 | 6,0 | 6,0 | 5,7 | 4,7 | 2,0 | 8,5 | 7,3 | 10,0 | 5,3 | 4,2 | 8,2 |
| Alcobendas (28006) | 420 | 7,1 | 9,9 | 3,3 | 2,2 | 3,4 | 9,2 | 10,0 | 10,0 | 7,6 | 9,6 | 8,8 |

Zaragoza entra en el 3 % superior (puesto 88, percentil 98,9): destaca en agua (9,1) y renovables (7,0), pero baja en latencia (3,7; el IXP más cercano está a 244 km) y en clima (2,8). Madrid y Barcelona tienen percentil 95,4 y Alcobendas 94,8. Madrid y Alcobendas salen lastrados por renovables (3,3) y sobre todo por agua (2,2, la nota más baja del país); Barcelona, por renovables (1,9). Talavera, con buen terreno (8,2) y conectividad (8,5), queda en el 40 % superior del ranking (percentil 59,7) por clima (2,0) y talento (4,2).

### Correlación entre dimensiones (Spearman)

| | Ene | Ren | Agu | Cli | Con | Lat | Sis | Log | Tal | Ter |
|---|---|---|---|---|---|---|---|---|---|---|
| Energía | 1,00 | -0,23 | 0,07 | -0,17 | 0,21 | -0,03 | -0,16 | 0,47 | 0,46 | 0,20 |
| Renovables | -0,23 | 1,00 | -0,02 | 0,47 | -0,20 | -0,14 | 0,53 | -0,40 | -0,55 | 0,14 |
| Agua | 0,07 | -0,02 | 1,00 | 0,23 | -0,11 | -0,32 | 0,15 | 0,03 | 0,04 | -0,18 |
| Clima | -0,17 | 0,47 | 0,23 | 1,00 | -0,27 | -0,05 | 0,37 | -0,20 | -0,23 | -0,24 |
| Conectividad | 0,21 | -0,20 | -0,11 | -0,27 | 1,00 | 0,09 | -0,12 | 0,25 | 0,23 | 0,39 |
| Latencia | -0,03 | -0,14 | -0,32 | -0,05 | 0,09 | 1,00 | 0,17 | -0,08 | 0,10 | 0,15 |
| Sismicidad | -0,16 | 0,53 | 0,15 | 0,37 | -0,12 | 0,17 | 1,00 | -0,38 | -0,41 | 0,12 |
| Logística | 0,47 | -0,40 | 0,03 | -0,20 | 0,25 | -0,08 | -0,38 | 1,00 | 0,72 | 0,23 |
| Talento | 0,46 | -0,55 | 0,04 | -0,23 | 0,23 | 0,10 | -0,41 | 0,72 | 1,00 | 0,06 |
| Terreno | 0,20 | 0,14 | -0,18 | -0,24 | 0,39 | 0,15 | 0,12 | 0,23 | 0,06 | 1,00 |

Ningún par supera 0,75, así que no hay dimensiones redundantes. El más alto es **logística-talento (0,72)**: probablemente ambas reflejan la cercanía a zonas pobladas (autopistas y aeropuertos están donde hay población). Siguen renovables-talento (-0,55) y renovables-sismicidad (0,53): las regiones con más renovables parecen ser las menos pobladas y de menor riesgo sísmico, lo que hace que renovables y talento tiren en sentidos contrarios. Con pesos iguales, la cercanía a población (logística, talento y, en parte, energía) pesaba en la práctica más que 2/10 de la nota; el perfil «CPD grande» (D152) reduce ese peso a 12 % en logística y talento (6 % cada una) y da 18 % a energía.

### Sensibilidad a los pesos

Los pesos entre dimensiones se aprobaron en el Gate 2 (D152) y sustituyen a los pesos iguales de D03. La tabla pone frente a frente las cifras publicadas con pesos iguales (versión anterior, solo como referencia, no recalculadas) y las actuales:

| Indicador | Pesos iguales (anterior) | Pesos actuales |
|---|---|---|
| Nota global, mínimo – máximo | 3,2 – 8,0 | 2,9 – 7,9 |
| Nota global, mediana (cuartiles) | 5,9 (5,3 y 6,4) | 5,8 (5,2 y 6,3) |
| Nota global, media | 5,86 | 5,71 |
| Percentil mediano de los 33 CPD | 94,9 | 92,7 |
| CPD en el top 10 % / en el top 25 % | 20 / 21 | 20 / 21 |
| Madrid (28079), puesto | 126 | 371 |
| Barcelona (08019), puesto | 214 | 375 |
| Zaragoza (50297), puesto | 139 | 88 |
| Alcobendas (28006), puesto | 187 | 420 |
| Talavera de la Reina (45165), puesto | 2.820 | 3.278 |

**Lectura:**

- **El top apenas cambia.** 13 de los 20 municipios del top 20 con pesos iguales siguen en el top 20 actual, y 9 de los 10 primeros siguen en el top 10 (Terrassa sale del top 10 y entra Villalbilla de Burgos). El percentil mediano de los CPD baja de 94,9 a 92,7, y el número de CPD en el top 10 % y en el top 25 % no cambia.
- **La bajada de Madrid se debe sobre todo al agua** (D152): el peso del agua sube de 0,10 a 0,14 y Madrid y Alcobendas puntúan 2,2 en agua, la nota más baja del país. Así bajan del puesto 126 al 371 y del 187 al 420. Barcelona (agua 4,2) baja del 214 al 375, y Zaragoza (agua 9,1) sube del 139 al 88.
- **En la media por CCAA**, Cantabria sigue la primera (6,73). Madrid baja del segundo al tercer puesto (6,13 frente a 6,58 con pesos iguales) y País Vasco pasa al segundo (6,25).
- La prueba de sensibilidad con un peso a cero (una dimensión cada vez) de la versión anterior no se ha repetido con los pesos actuales, así que sus cifras no se citan aquí.
- Los pesos entre dimensiones son una decisión del equipo (D152). El dashboard permite cambiarlos sin recalcular percentiles.

## Limitaciones

- **Indicadores regionales con muchos empates.** `pct_renovable` y `pct_estudios_superiores` solo tienen 19 valores distintos (uno por CCAA; el grupo mayor reúne el 27,6 % de los municipios) y `estres_hidrico_score` 51. Con rango promedio, todos los municipios de una CCAA reciben la misma nota y la dimensión **renovables no distingue entre municipios de una misma comunidad**. Por eso su máximo es 8,8 y no 10.
- **Sismicidad poco discriminante.** El 68 % de los municipios saca 10, así que casi no diferencia entre ellos; solo penaliza a 722 municipios (los de los tramos de 6, 4 y 2 puntos, 8,9 %), sobre todo del sureste.
- **Rango en vez de magnitud.** Un percentil dice quién está mejor, no cuánto: la diferencia entre el 50 % y el 51 % de los municipios es igual de grande en nota que entre dos municipios muy separados en kilómetros. Una distancia de 8 o 9 km a una subestación puede ser indiferente en la práctica y aun así cambia la nota.
- **Los percentiles dependen del conjunto.** Se calculan sobre los 8.131 municipios actuales; si se añade o quita alguno, cambian todas las notas. Las notas no son comparables entre versiones del dato.
- **Calidad de los datos de partida.** Voltaje ausente en el 69 % de las subestaciones de OSM (distancias a 220 y 400 kV sobreestimadas, D85); suelo industrial de OSM incompleto en el rural (D90); pendiente de un modelo de superficie (D91); asignación municipio-demarcación hidrográfica por provincia (D37); IXP de PeeringDB con coordenadas dudosas (D87, D108); clima de estaciones AEMET con vecino más cercano (D105).
- **Pesos de criterio.** Los pesos internos y entre dimensiones no están calibrados con evidencia: los segundos son el perfil «CPD grande» aprobado en el Gate 2 (D152). Con la nota redondeada a 1 decimal solo hay 51 valores distintos de la nota global, por eso el ranking usa la nota sin redondear.
- **Municipios pequeños y costeros.** Un municipio pequeño con un indicador excepcional (p. ej. suelo industrial) puede entrar alto sin que el resto de condiciones lo justifique.
- **Dimensiones ausentes.** No hay nota de inundabilidad ni de precio del suelo (D04, D05). El precio entra en el CAPEX de [M2](m2-capex-opex.md).
- **La nota no es una probabilidad ni un coste.** Una nota alta no garantiza viabilidad económica ni disponibilidad real de suelo o potencia eléctrica.
- **Los CPD existentes de PeeringDB** (33 municipios) son una muestra incompleta y sesgada hacia las grandes ciudades; su posición alta en el ranking no prueba que la nota sea correcta.

## Decisiones relacionadas
Ver la [bitácora](../bitacora.md): D02 (media de dimensiones), D03 (pesos iguales, sustituidos por D152), D04 (terreno), D124 (suelo industrial), D125 (tramos sísmicos) y las decisiones de M1 de la tarea T14 (D126 en adelante), en particular D152 (perfil «CPD grande») y D153 (Gate 2 superado).
