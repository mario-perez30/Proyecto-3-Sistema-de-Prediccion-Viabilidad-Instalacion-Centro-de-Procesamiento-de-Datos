> 🌐 **Castellano** · [English](en/02_origen_datos.md) · [Català](ca/02_origen_datos.md)

# 2. Informe de origen de datos

Este informe documenta de dónde sale cada dato, cómo se obtiene, con qué frecuencia se actualiza y bajo qué licencia se usa.

## 2.1 Electricidad: Red Eléctrica de España (REData)

| Atributo | Valor |
|---|---|
| Organismo | Red Eléctrica de España (grupo Redeia), operador del sistema eléctrico |
| Acceso | API REST pública `https://apidatos.ree.es/es/datos/...`, sin clave |
| Formato | JSON (`included[].attributes.values[] = {value, percentage, datetime}`) |
| Licencia | Reutilización libre con cita de la fuente (Red Eléctrica / REData) |
| Actualización | Diaria. La demanda del día anterior se publica a primera hora; el precio del día siguiente, tras la casación del mercado (~13:00) |
| Código | `src/cpd/etl/ree_client.py`, `src/cpd/etl/electricidad.py` |

### Conjuntos descargados

| Tabla | Recurso de la API | Granularidad | Periodo | Unidad |
|---|---|---|---|---|
| Demanda nacional | `demanda/evolucion` | Diaria | 2011 → ayer | MWh |
| Demanda por CCAA | `demanda/evolucion` con `geo_limit=ccaa&geo_ids=<id>` | Mensual | 2015 → último mes | MWh |
| Demanda peninsular en tiempo real (real y prevista por REE) | `demanda/demanda-tiempo-real` | Cada 5 minutos, agregada a horas (media y punta). Un mes por consulta | 2019 → ayer | MW |
| Precio del mercado diario (spot) | `mercados/precios-mercados-tiempo-real` | Horaria (cuartohoraria desde el 1-10-2025) | 2014 → ayer | €/MWh |
| PVPC (tarifa regulada) | `mercados/precios-mercados-tiempo-real` | Horaria | 2014 → ayer | €/MWh |

### Límites de la API y cómo se resuelven

La API limita el periodo de cada consulta según la granularidad: una consulta horaria no puede pasar de un mes y una diaria no puede pasar de un año. Si se pide más, devuelve un error genérico ("Los datos solicitados no están disponibles"). El cliente:

1. **Trocea** el periodo en años (diario y mensual) o meses (horario), alineados con el calendario.
2. **Reintenta** cada consulta hasta 4 veces con espera exponencial (1, 2, 4, 8 s).
3. **Guarda** cada respuesta en `data/raw/ree/<recurso>/<inicio>_<fin>_<granularidad>.json`. Los trozos de periodos cerrados no se vuelven a pedir; el trozo que contiene la fecha actual sí, porque todavía cambia.

### Identificadores de comunidad autónoma (`geo_ids`)

Andalucía 4 · Aragón 5 · Cantabria 6 · Castilla-La Mancha 7 · Castilla y León 8 · Cataluña 9 · País Vasco 10 · Principado de Asturias 11 · Ceuta 12 · Comunidad de Madrid 13 · Navarra 14 · Comunitat Valenciana 15 · Extremadura 16 · Galicia 17 · Illes Balears 18 · Canarias 19 · La Rioja 20 · Región de Murcia 21 · Melilla 8745.

### Particularidades detectadas

- **Zona horaria**: la API devuelve fechas con desfase (`+01:00` en invierno y `+02:00` en verano). Se convierten a UTC para tener una clave única por hora y a hora local de Madrid para el análisis. El último domingo de octubre tiene 25 horas y el de marzo, 23.
- **Mercado cuartohorario**: desde el 1 de octubre de 2025 el mercado diario casa cada 15 minutos. Para tener una serie homogénea desde 2014 se calcula la media horaria de los cuatro cuartos de hora.
- **Demanda cada 5 minutos**: solo existe desde el 01-01-2019. Unos 11 días tienen 18 horas sin lecturas en la propia fuente; se dejan como huecos. El apagón del 28-04-2025 se conserva como dato real.
- **Melilla sin datos**: la API devuelve siempre un error 502 para la demanda de Melilla (`geo_id` 8745). El ETL lo registra como aviso y continúa con las otras 18 comunidades y ciudades autónomas.
- **Precios nulos y negativos**: desde 2024 son frecuentes las horas con precio 0 o negativo (unas 800-950 al año) por exceso de producción solar y eólica. Son datos reales y no se eliminan, pero impiden usar logaritmos o el error porcentual (MAPE) en los modelos de precio diario.

## 2.2 Temperatura: AEMET OpenData

| Atributo | Valor |
|---|---|
| Organismo | Agencia Estatal de Meteorología (AEMET) |
| Acceso | API REST `https://opendata.aemet.es/opendata/api/...` con **clave gratuita** (`AEMET_API_KEY` en `.env`) |
| Formato | JSON en dos pasos: la consulta devuelve una URL temporal con los datos. Números con coma decimal |
| Licencia | Reutilización con cita de la fuente ("© AEMET") |
| Límites | 6 meses por consulta de datos diarios; unas pocas peticiones por minuto (HTTP 429) |
| Código | `src/cpd/etl/aemet.py` |

| Tabla | Recurso | Contenido | Periodo |
|---|---|---|---|
| Temperatura por estación | `valores/climatologicos/diarios/datos/.../estacion/<lista>` | Temperatura media, máxima y mínima diaria de 18 estaciones (una por comunidad: el aeropuerto o el observatorio de la capital) | 2011 → hace ~2 días |
| Temperatura nacional | Calculada | Media diaria ponderada por la **demanda eléctrica de cada comunidad**, más grados-día de frío y de calor | Ídem |
| Previsión | `prediccion/especifica/municipio/diaria/<INE>` | Máxima y mínima de los próximos 7 días en el municipio de cada estación | Próximos 7 días |

Estaciones usadas: Sevilla Aeropuerto (AN), Zaragoza Aeropuerto (AR), Santander Aeropuerto (CB), Toledo (CM), Valladolid (CL), Barcelona Aeropuerto (CT), Bilbao Aeropuerto (PV), Asturias Aeropuerto (AS), Ceuta (CE), Madrid Retiro (MD), Pamplona Aeropuerto (NC), València (VC), Badajoz Aeropuerto (EX), Santiago de Compostela Aeropuerto (GA), Palma de Mallorca Aeropuerto (IB), Gran Canaria Aeropuerto (CN), Logroño Aeropuerto (RI) y Murcia (MC).

## 2.3 Territorio: INE, Eurostat GISCO, AEMET (todas las estaciones), transporte y PeeringDB

| Fuente | Fichero o recurso | Uso | Licencia |
|---|---|---|---|
| INE | `diccionario26.xlsx` (relación de municipios) | Código INE, nombre y comunidad de los 8.132 municipios | Reutilización con cita |
| INE | `pobmun.zip` (padrón 1996-2025) | Población de 2025 y 2015 | Reutilización con cita |
| Eurostat GISCO | `LAU_RG_01M_2024_4326.geojson` (150 MB, se descarga una vez) | Superficie y centroide del polígono principal de cada municipio | © EuroGeographics, con cita |
| AEMET | Inventario y datos diarios de las 926 estaciones (2023-2025), en lotes de 25 | Clima reciente de cada municipio (estación más cercana) | © AEMET |
| PeeringDB | `api/fac?country=ES` | 69 CPD existentes con coordenadas, para validar la puntuación | Reutilización con cita |
| OpenStreetMap (API Overpass) | `telecom=data_center` y `building=data_center` (consulta del 03-12-2026) | 98 elementos; los 22 a menos de 500 m de uno de PeeringDB se descartan. Con los 69 de PeeringDB suman 145 centros, 99 en municipios españoles (51 municipios), para la validación M4 (`etl/centros_datos.py`) | ODbL, © colaboradores de OpenStreetMap |
| OpenStreetMap (API Overpass) | Nodos `highway=motorway_junction` de España | 9.968 salidas de autopista y autovía: distancia a la más cercana | ODbL, © colaboradores de OpenStreetMap |
| OurAirports | `airports.csv` | 42 aeropuertos españoles grandes o medianos con vuelos regulares: distancia al más cercano | Dominio público |

Los Excel del INE cambian la fila de la cabecera según el año; el lector la detecta buscando la columna `CPRO`.

Los servidores públicos de Overpass se saturan a menudo. El ETL reintenta con esperas crecientes y, si hace falta, usa un segundo servidor. Solo los consulta la primera vez: después lee la copia de `data/raw/osm`.

## 2.4 Conectividad (módulo de Arnau Higueras)

El catálogo completo, con URL y licencia de cada fuente, está en [`data/FUENTES.md`](https://github.com/mario-perez30/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos/blob/main/data/FUENTES.md). Código: `src/cpd/etl/conectividad.py`.

| Fuente | Contenido | Uso | Licencia |
|---|---|---|---|
| Secretaría de Estado de Telecomunicaciones (SETID), cobertura de banda ancha | % de hogares de cada municipio con FTTH, con 100 Mbps y con 1 Gbps en máxima demanda, junio de 2023 a 2025 (hoja `Municipio_%hogar`) | `cobertura_ftth`, `cobertura_100mbps`, `cobertura_1gbps` (fracción 0-1) del último año con dato (2025) | Datos abiertos de la AGE, reutilización con cita |
| PeeringDB (`ix`, `ixfac`, `fac`) | 18 puntos neutros (IXP) de España; cada uno se sitúa en la media de las coordenadas de los centros de datos donde tiene presencia | `dist_ixp_km` e `ixp_cercano`: distancia en línea recta desde el centroide del municipio | Reutilización con cita |

Particularidad: PeeringDB da a los dos ESpanix de Barcelona y Madrid las coordenadas de Irueste (Guadalajara), a 66 km de Madrid y 434 km de Barcelona. Se corrigen a mano (`CORRECCIONES_IXP`) para no falsear la distancia de 3.500 municipios.

Resultado (`data/processed/conectividad_municipios.parquet`, 8.132 filas, sin nulos): mediana de cobertura FTTH del 91,6 % y de 1 Gbps del 89,9 %; 877 municipios con menos de la mitad de hogares con fibra; mediana de 180 km al IXP más cercano y 683 municipios a menos de 50 km de uno.

Las demás fuentes de conectividad que descargó Arnau (test de velocidad de la CNMC, Ookla, TeleGeography, series provinciales de la CNMC) quedan fuera de la integración: no entran en la puntuación y su descarga no forma parte de `python -m cpd descargar` (ver la sección 9.7).

## 2.5 Fuentes que faltan

| Área | Fuente prevista | Variables del enunciado |
|---|---|---|
| Suelo y riesgos | Catastro | Suelo disponible (la inundación está preparada en 2.15, a falta de la descarga manual) |
| Red eléctrica | REE (capacidad de acceso en nudos), CNMC | Capacidad de la red en los nudos (hoy solo se mide la distancia a la subestación) |

Clima (AEMET), agua, conectividad, sismicidad y relieve ya están integrados (apartados 2.2, 2.3 y 2.7 a 2.14).

## 2.6 Calidad de los datos

Cada ejecución del ETL genera `data/processed/validacion_electricidad.json` con, por tabla: número de filas, periodo, nulos por columna, duplicados, huecos en el calendario y valores fuera de rango. Los resultados de la última ejecución están en el [informe de análisis](04_analisis_datos.md#41-calidad-de-los-datos).

## 2.7 Infraestructura eléctrica, puertos y suelo industrial (OpenStreetMap)

Código: `src/cpd/etl/infraestructura.py`. Tres consultas a la API Overpass (ODbL), con la misma política de reintentos que el transporte; las respuestas se guardan en `data/raw/osm` y no se repiten.

| Variable | Origen | Cálculo |
|---|---|---|
| `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km` | `power=substation` | Voltaje máximo de la etiqueta `voltage`; distancia en línea recta a la subestación de al menos 220 kV y de al menos 400 kV más cercana |
| `dist_puerto_km` | `landuse=port`, `harbour=yes` | Se excluyen por nombre los puertos deportivos, clubes náuticos y marinas |
| `pct_suelo_industrial` | `landuse=industrial` | % del término municipal ocupado por polígonos industriales, uniendo los solapes y usando los contornos de GISCO en EPSG:3035 |

Resultado (8.132 filas, sin nulos): mediana de 16,1 km a una subestación de 220 kV o más y de 27,0 km a una de 400 kV; 2.445 municipios a menos de 10 km de la primera; 3.998 municipios con algo de suelo industrial (el resto tiene 0 %). Limitación: OpenStreetMap es colaborativo y puede faltar alguna subestación o polígono.

## 2.8 Relieve: Copernicus DEM GLO-90

Código: `src/cpd/etl/relieve.py`. Modelo digital del terreno de 90 m (AWS Open Data, sin registro), en 408 teselas de 1° x 1° que cubren España (las que no existen en el bucket son mar y devuelven 404). Cada tesela se remuestrea a unos 180 m y se calcula la pendiente en % con el método de Horn; la estadística zonal usa los contornos de GISCO. Salida: `pendiente_media_pct` y `pct_terreno_llano` (celdas con pendiente menor del 5 %). Mediana de pendiente media: 7,6 %; 1.817 municipios con al menos el 80 % del terreno llano. Licencia: Copernicus DEM, uso libre con atribución.

## 2.9 Sismicidad: NCSR-02 (BOE)

Código: `src/cpd/etl/sismicidad.py`. El anejo 1 de la Norma de Construcción Sismorresistente (BOE 11-10-2002) lista los términos municipales con aceleración sísmica básica `ab` de 0,04 g o más. La tabla se extrae del PDF con `pdfplumber` y se empareja con el INE por provincia y nombre normalizado (alias manuales para los cambios de nombre). Los municipios no listados valen 0 g. Resultado: 2.608 municipios listados y 5.524 con 0 g; máximo de 0,25 g. Reutilización con cita del BOE (Ley 37/2007).

## 2.10 Estrés hídrico: WRI Aqueduct 4.0

Código: `src/cpd/etl/agua.py`. El ZIP global de Aqueduct 4.0 (CC BY 4.0) trae las subcuencas del mundo. Se usan el estrés hídrico actual (`bws_score`, 0-5, y su categoría 0-4) y el escenario *business as usual* de 2050 (`bau50_ws_x_s`). Cada municipio recibe el valor de la subcuenca donde cae su centroide; si no hay dato o cae fuera, la subcuenca válida más cercana (`estres_hidrico_imputado`: 3 municipios). Resultado: mediana de 3,7 en 2025 y de 4,6 en 2050 (escala 0-5); 3.358 municipios en la categoría más alta (4).

El `bws_score` **se satura en 5** (ratio extracciones/recurso de 1,6 o más) y empata a 1.783 municipios en el máximo. Por eso el ETL añade campos sin tope, de la misma tabla de Aqueduct:

| Campo | Aqueduct | Contenido |
|---|---|---|
| `estres_hidrico_ratio` y `estres_hidrico_2050_ratio` | `bws_raw`, `bau50_ws_x_r` | Ratio extracciones/recurso renovable, actual y a 2050 |
| `estres_hidrico_indice` y `estres_hidrico_2050_indice` | derivados | `1 + log2(ratio / 0,1)`: la escala logarítmica de Aqueduct sin tope (1 = 10 %, 4 = 80 %, 5 = 160 %; 0 por debajo del 5 %). En España va de 0 a 7,6, con mediana de 3,7 |
| `riesgo_sequia` | `drr_score` | Riesgo de sequía, 0-5 |
| `variabilidad_interanual` | `iav_score` | Variabilidad interanual del suministro, 0-5 |
| `variabilidad_estacional` | `sev_score` | Variabilidad estacional, 0-5 |

Aqueduct mide la subcuenca donde cae el municipio; las grandes ciudades se abastecen de embalses de otras subcuencas, así que el valor local puede exagerar su riesgo de suministro (sección 4.11 del [informe de análisis](04_analisis_datos.md)).

## 2.11 Datos por comunidad y provincia

| Fuente | Contenido | Uso | Licencia |
|---|---|---|---|
| REE (REData), `generacion/evolucion-renovable-no-renovable` | Generación renovable y no renovable de cada comunidad, último año completo (2025) | `pct_renovable` (`renovables_ccaa.parquet`) | CC BY 4.0, cita de REE |
| INE, tabla 28191 (EAES) | Salario medio anual por comunidad | `salario_medio_eur`; Ceuta y Melilla se imputan con la media nacional ponderada | Reutilización con cita del INE |
| INE, tabla 66018 (EPA) | % de población con educación superior por comunidad | `pct_estudios_superiores` | Ídem |
| INE, tabla 74959 | Coste unitario del agua (1,09 €/m³, 2024, nacional) | `precio_agua_eur_m3` para los costes | Ídem |
| MIVAU, Boletín Estadístico | Precio medio del m² de suelo urbano por provincia (media de los trimestres del último año completo) | `precio_suelo_urbano_eur_m2` para los costes; Ceuta y Melilla toman la provincia más cercana | Reutilización de información del sector público con cita |

Código: `src/cpd/etl/renovables.py` y `socioeconomia.py`. No hay fuente abierta del suelo industrial: se usa el suelo urbano y los costes lo corrigen con un factor (sección 4.12). `renovables_ccaa` tiene 19 filas y desde la decisión I18 llegan las 19 al almacén (antes Melilla se perdía porque `dim_territorio` no la incluía).

## 2.12 Mapa de municipios

Código: `src/cpd/etl/geometrias.py`. Parte del mismo GeoJSON de GISCO (LAU 2024) que ya usa `municipios` y lo simplifica de forma topológica (`coverage_simplify`, tolerancia de 300 m en EPSG:3035, 5 decimales) para que los vecinos no tengan huecos ni solapes. Escribe `data/processed/mapa_municipios.geojson` (8.132 polígonos, unos 6 MB; límite de 15 MB) que dibuja la pestaña «Mapa» del dashboard.

## 2.13 Demografía, renta y paro: INE (ADRH) y SEPE

Código: `src/cpd/etl/demografia.py` → `demografia_municipios.parquet` (8.132 filas; decisión I19).

| Fuente | Contenido | Variables | Licencia |
|---|---|---|---|
| INE, Atlas de Distribución de Renta de los Hogares, tabla 30832 | Indicadores demográficos por municipio, último año (2024) | `edad_media`, `pct_menor_18`, `pct_65_mas` (envejecimiento) | Reutilización libre citando al INE |
| INE, ADRH, tabla 30824 | Renta media por municipio (2024) | `renta_neta_persona_eur` (8 municipios sin dato) | Ídem |
| SEPE, datos abiertos, paro registrado por municipios | Parados registrados de cada mes de 2025 | `paro_registrado` (media de los 12 meses) y `paro_registrado_pct` | Datos abiertos del SEPE, con cita |

- Los CSV del ADRH incluyen distritos y secciones censales y pesan unos 400 MB cada uno. Al descargarlos se guardan solo las filas municipales (unos 35 MB): esa es la zona bruta que queda en `data/raw/ine_adrh`.
- No hay población activa por municipio, así que la tasa se calcula sobre la población de 18 a 64 años del ADRH: **es un indicador de paro registrado, no la tasa de paro de la EPA**. La mediana es del 6,5 %. En municipios muy pequeños puede superar el 100 %, porque el SEPE asigna parados por domicilio y la población de 18 a 64 es muy baja.
- El SEPE publica como «<5» los municipios con menos de 5 parados; se toma el punto medio (2,5).

## 2.14 Humedad y viento: AEMET

Salen de los mismos datos diarios de las ~900 estaciones que el clima (2.3), que ya traían la humedad relativa media (`hrMedia`), la velocidad media del viento (`velmedia`) y la racha máxima (`racha`). Muchas estaciones no miden viento, así que cada variable se toma de la estación más cercana que la mide con al menos un 80 % de días con dato, y no de la estación asignada para la temperatura. Variables: `humedad_media_pct`, `viento_medio_ms` y `racha_max_ms` en `clima_municipios.parquet`.

## 2.15 Riesgo de inundación: SNCZI (MITECO)

Código: `src/cpd/etl/inundacion.py` → `inundacion_municipios.parquet`. La variable `pct_inundable_t100` es el % de la superficie del municipio dentro de la lámina de inundación de 100 años de periodo de retorno, el escenario de probabilidad media que usa la normativa de usos del suelo. Un 0 significa que no hay zona inundable **cartografiada**: el SNCZI solo cubre las Áreas de Riesgo Potencial Significativo de Inundación.

**Descarga manual.** El portal de descargas de MITECO pide resolver un CAPTCHA, así que el ETL no puede bajar los ficheros. Hay que descargar a mano `laminasPB-q100.zip` (península y Baleares) y `laminasCanarias-q100.zip` desde la [página de láminas de inundación](https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/zi-lamina.html) y dejarlos en `data/raw/snczi/`. Sin ellos, `python -m cpd descargar` avisa, el indicador queda pendiente y la ficha no lo muestra. Licencia: uso libre citando la autoría de MITECO.
