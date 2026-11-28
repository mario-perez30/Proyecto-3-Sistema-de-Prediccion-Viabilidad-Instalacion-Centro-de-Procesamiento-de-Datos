# Análisis exploratorio

Análisis exploratorio (EDA) de los indicadores municipales (`data/silver/indicadores.parquet`, 8.131 municipios × 44 columnas) y de las series diarias de precio spot y demanda del almacén. El cuaderno completo es `notebooks/01-eda.ipynb`, ejecutable de principio a fin con `uv run jupyter nbconvert --to notebook --execute notebooks/01-eda.ipynb`. Las figuras se generan en `documentacion/img/eda_*.png`.

## Resumen

- **Calidad:** 8.131 municipios sin duplicados. Solo `crecimiento_10a_pct` tiene nulos (14 municipios, 0,17 %). Hay cinco marcas de imputación (salario 2, precio del suelo 2, estrés hídrico 1), y `precio_agua_eur_m3` es constante, así que se excluye de gráficos y correlaciones.
- **Distribuciones:** muchas variables de distancia, población y superficie tienen cola larga; se representan en escala log10(x+1). Las coberturas de fibra tienen cola a la izquierda.
- **Correlaciones:** 14 pares con |ρ| > 0,6 en algún método. Varios son redundancias dentro de una misma dimensión del scoring.
- **Municipios con CPD:** los 33 municipios con CPD existente se diferencian del resto en los 10 indicadores analizados (q de Benjamini-Hochberg < 0,05). Su perfil es urbano.
- **Series:** el precio spot tuvo un pico en 2022; la demanda es estable. La estacionalidad del precio es fuerte.

## Calidad de los datos

![Distribución de los indicadores por dimensión](img/eda_distribuciones.png)

Los tipos y rangos son coherentes. Los imputados son marginales: el salario y el precio del suelo imputados corresponden a Ceuta y Melilla, según `reports/calidad.md`. El detalle por columna está en ese informe; aquí solo se resume lo que condiciona el análisis.

## Distribuciones por dimensión

Los indicadores se agrupan por las dimensiones del scoring (`config/scoring.yaml`) y, al final, por costes y CPD existente. Se usan mediana, IQR y asimetría porque la media es sensible a los extremos.

Variables con asimetría mayor que 2 y escala log10(x+1): distancia a subestación de 220 kV (asimetría 3,07), de 400 kV (9,05), al IXP (5,37), población a 50 km (3,32), superficie (6,08), suelo industrial (8,40), sismicidad (2,29) y número de CPD (60,5).

- **Población a 50 km:** mediana de 324.383 habitantes, IQR de 693.191.
- **Cobertura de fibra:** mediana 0,92 (fracción 0-1), con 12 % de municipios fuera de 1,5·IQR por la cola izquierda: son municipios rurales, no errores.
- **Sismicidad:** mediana 0 g; IQR 0,04 g. La mayoría de municipios vale 0 g, por lo que el scoring puntúa por tramos de la NCSE-02 (D125).

## Mapa de indicadores clave

![Indicadores clave por municipio](img/eda_mapa_indicadores.png)

Mapa de coordenadas sin proyección ni cartografía, solo para ver patrones espaciales. Las Canarias aparecen a la izquierda y se conservan.

- **Distancia a 220 kV:** las distancias mayores se concentran en el interior centro y sur.
- **Estrés hídrico:** los valores altos dominan el sur y el arco mediterráneo.
- **Temperatura media:** las más altas están en el sur y el Guadalquivir; las más bajas, en la montaña del norte y del interior.
- **Cobertura FTTH:** casi todo el territorio tiene cobertura alta; los huecos son rurales y se agrupan en el interior norte y centro.

## Correlaciones: Pearson, Spearman y Kendall

Se calculan sobre 26 variables continuas (325 pares), sin las de CPD existente, en escala original.

![Correlación de Pearson](img/eda_correlacion_pearson.png)

![Correlación de Spearman](img/eda_correlacion_spearman.png)

![Correlación de Kendall](img/eda_correlacion_kendall.png)

Pares con |ρ| > 0,6: Pearson 11, Spearman 13, Kendall 7 (14 en total). Los más fuertes con Spearman:

| Par de variables | Pearson | Spearman | Kendall |
|---|---:|---:|---:|
| pendiente media con % terreno llano | -0,844 | -0,976 | -0,871 |
| estrés hídrico score con estrés hídrico 2050 | 0,913 | 0,922 | 0,809 |
| % estudios superiores con salario medio | 0,906 | 0,917 | 0,843 |
| cobertura FTTH con cobertura 1 Gbps | 0,886 | 0,894 | 0,836 |
| % renovable con precio del suelo urbano | -0,713 | -0,814 | -0,628 |

**Pearson frente a Spearman.** De los 325 pares, 24 difieren en más de 0,2. Hay tres causas:

- **Bloque canario.** `dist_subestacion_400kv_km` con `dist_ixp_km` da Pearson 0,808 y Spearman 0,005. Los 88 municipios canarios están a 1.000-1.900 km de la infraestructura peninsular y dominan la magnitud. Sin ellos, Pearson es -0,034 y Spearman -0,028. Es un artefacto de la distancia de Canarias, no una relación entre municipios peninsulares.
- **Asimetría de la población.** `poblacion_50km` con `dist_puerto_km` (Pearson -0,065; Spearman -0,424) y con `dist_aeropuerto_km` (-0,326 frente a -0,585). La relación es monótona pero no lineal, y los pocos municipios metropolitanos la diluyen en Pearson.
- **No linealidad.** `pendiente_media_pct` con `pct_terreno_llano` (-0,844 frente a -0,976) y `pct_renovable` con `precio_suelo_urbano_eur_m2` (-0,71 frente a -0,81).

Kendall da, en la mayoría de los pares fuertes, valores absolutos más bajos que Spearman, como es habitual.

**Redundancias para el scoring.** Dentro de una misma dimensión hay indicadores casi duplicados: estrés hídrico actual y 2050 (0,92), cobertura FTTH, 100 Mbps y 1 Gbps (entre 0,71 y 0,89) y temperatura media, máxima y días de calor (entre 0,67 y 0,76). Su peso en la nota de la dimensión cuenta la misma señal dos veces. Se propone revisar los pesos de `config/scoring.yaml`; no se ha cambiado nada.

## Municipios con CPD existente frente al resto

![Municipios con CPD frente al resto](img/eda_cpd_comparacion.png)

Se comparan los 33 municipios con `hay_cpd = True` con los 8.098 restantes, con Mann-Whitney bilateral y corrección de Benjamini-Hochberg sobre 10 indicadores. El tamaño del efecto es el r de rangos biserial (0 = sin diferencia).

| Indicador | Mediana con CPD | Mediana resto | r | q (BH) |
|---|---:|---:|---:|---:|
| Distancia a autopista (km) | 0,87 | 9,26 | -0,83 | < 0,001 |
| Distancia a subestación 220 kV (km) | 3,89 | 16,16 | -0,79 | < 0,001 |
| Población a 50 km (hab.) | 2.425.667 | 322.889 | 0,79 | < 0,001 |
| Cobertura 1 Gbps (fracción) | 0,989 | 0,898 | 0,75 | < 0,001 |
| Cobertura FTTH (fracción) | 0,989 | 0,915 | 0,74 | < 0,001 |
| Precio del suelo urbano (EUR/m²) | 186,8 | 111,0 | 0,71 | < 0,001 |
| Temperatura media anual (°C) | 17,7 | 14,7 | 0,59 | < 0,001 |
| Salario medio (EUR) | 31.730 | 26.177 | 0,41 | < 0,001 |
| Distancia al IXP (km) | 22,6 | 180,1 | -0,28 | 0,006 |
| Estrés hídrico (puntos 0-5) | 4,54 | 3,68 | 0,21 | 0,032 |

**Lectura prudente.** Los 10 indicadores son significativos tras la corrección, pero el tamaño del efecto varía. El perfil de los CPD actuales es urbano, con mucha población, buena cobertura y cerca de autopista y subestación. Como la población y la distancia están muy ligadas al tamaño urbano, buena parte de la diferencia puede deberse a la urbanización común a casi todos los CPD. El análisis no ajusta por tamaño, con 33 casos, y describe el perfil sin establecer qué factores atraen a los CPD. El estrés hídrico es mayor en los municipios con CPD, algo que el scoring penaliza.

## Series temporales: precio spot y demanda

![Series diarias de precio spot y demanda](img/eda_series_diarias.png)

Precio spot (mercado diario, EUR/MWh) de 2014 a 2026 y demanda diaria (MWh/día). La media móvil es de 30 días y la franja sombreada marca 2022.

| Año | Media precio (EUR/MWh) | Máximo diario (EUR/MWh) | Demanda media (MWh/día) |
|---:|---:|---:|---:|
| 2019 | 47,7 | 69,4 | 682.895 |
| 2021 | 111,9 | 383,7 | 664.509 |
| 2022 | 167,5 | 545,0 | 645.208 |
| 2023 | 87,1 | 151,4 | 633.910 |
| 2024 | 63,0 | 146,7 | 638.328 |
| 2025 | 65,3 | 144,9 | 659.184 |
| 2026 (hasta el 28 de nov.) | 90,4 | 246,0 | 673.058 (330 días) |

- **Crisis de 2022:** la media anual del precio spot fue de 167,5 EUR/MWh, 3,51 veces la de 2019. El máximo diario llegó a 545,0 EUR/MWh. La serie vuelve a bajar a 87,1 en 2023 y a 63,0 en 2024. Las causas no se analizan en el EDA; la serie muestra el efecto y su duración.
- **Demanda:** mucho más estable (medias anuales entre 633.910 y 694.703 MWh/día). La crisis es de precio, no de demanda.
- **2026** es un año incompleto y no es comparable con los años completos.

## Estacionalidad mensual

![Estacionalidad mensual](img/eda_estacionalidad_mensual.png)

El índice estacional divide cada día entre la media de su año y promedia por mes, usando solo años completos (2014-2025). Así se separa la estacionalidad del nivel, que cambia mucho en 2021-2023.

- **Precio spot:** mínimo en primavera (abril, 0,708; mayo, 0,780) y máximo en otoño e invierno (diciembre, 1,194; octubre, 1,146). El máximo es 1,7 veces el mínimo.
- **Demanda:** patrón más plano, de 0,927 en mayo a 1,073 en enero.

Para el modelo M3, la estacionalidad mensual del precio es grande y debe incluirse. El cambio de nivel de 2021-2023 requiere tratarlo como régimen o punto de cambio, y la media móvil sirve para inspeccionar la serie, no como predictor.

## Limitaciones

- Las correlaciones describen asociaciones entre municipios, no causas. Los municipios vecinos comparten valores espaciales y no son observaciones independientes.
- Los valores climáticos son por estación AEMET, así que varios municipios comparten el mismo valor.
- Las distancias de Canarias a infraestructura peninsular no son comparables con las de la península.
- El índice estacional y las comparaciones se hacen sin ajustar por tamaño urbano.
