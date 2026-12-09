# Fuentes de datos

Catálogo de las fuentes que usa la plataforma. La zona bruta está en `data/raw/` (cada carpeta con su `_meta.json` o la tabla `data/raw/_descargas.csv`) y se regenera con `python -m cpd descargar`. La descripción y las cifras de cada fuente están en el [informe de origen de datos](../docs/02_origen_datos.md).

## Fuentes integradas en el pipeline

| Fuente | Carpeta en `data/raw/` | Contenido | Licencia | Módulo |
|---|---|---|---|---|
| Red Eléctrica de España (REData) | `ree/` | Demanda, precios y generación renovable por comunidad | CC BY 4.0, cita de REE | `etl/electricidad.py`, `etl/renovables.py` |
| AEMET OpenData | `aemet/` | Temperatura y clima por estación | © AEMET, cita de la fuente | `etl/aemet.py`, `etl/clima_municipal.py` |
| INE: relación de municipios y padrón | `ine/` | 8.132 municipios y población | Reutilización con cita del INE | `etl/municipios.py` |
| INE, tablas 28191, 66018 y 74959 (API Tempus) | `ine/` | Salario medio y % de estudios superiores por comunidad; coste unitario del agua (1,09 €/m³) | Reutilización libre citando al INE | `etl/socioeconomia.py` |
| Eurostat GISCO, LAU 2024 | `gisco/` | Contornos municipales | © EuroGeographics, con cita | `etl/municipios.py`, `etl/geometrias.py` |
| SETID (Secretaría de Estado de Telecomunicaciones e Infraestructuras Digitales), cobertura de banda ancha | `cobertura/` | % de hogares con FTTH, 100 Mbps y 1 Gbps por municipio, junio de 2023 a 2025 | Datos abiertos de la AGE (datos.gob.es), reutilización con cita (Ley 37/2007) | `etl/conectividad.py` |
| PeeringDB | `peeringdb/` | Puntos neutros (IXP), centros de datos (validación) | Reutilización con cita | `etl/conectividad.py`, `viabilidad.py` |
| OpenStreetMap (Overpass) | `osm/` | Salidas de autovía, subestaciones, puertos y suelo industrial | ODbL 1.0, © colaboradores de OpenStreetMap | `etl/transporte.py`, `etl/infraestructura.py` |
| OpenStreetMap (Overpass), centros de datos | `osm/` | Elementos `telecom=data_center` y `building=data_center` (98, consulta del 03-12-2026); se unen a PeeringDB descartando los de OSM a menos de 500 m (22): 145 centros, para la validación M4 | ODbL 1.0, © colaboradores de OpenStreetMap | `etl/centros_datos.py` |
| OurAirports | `ourairports/` | Aeropuertos | Dominio público | `etl/transporte.py` |
| Copernicus DEM GLO-90 (AWS Open Data) | `mdt/` | Modelo digital del terreno de 90 m, 408 teselas | Copernicus DEM: uso libre con atribución (© Unión Europea, Copernicus) | `etl/relieve.py` |
| NCSR-02, anejo 1 (BOE-A-2002-19687) | `sismicidad/` | Aceleración sísmica básica `ab` por término municipal | Reutilización con cita del BOE (Ley 37/2007); aviso legal exacto pendiente de verificar | `etl/sismicidad.py` |
| WRI Aqueduct 4.0 | `agua/` | Estrés hídrico actual y a 2050 por subcuenca; campos sin tope `bws_raw` y `bau50_ws_x_r` (ratio extracciones/recurso) e indicadores `drr_score` (sequía), `iav_score` (variabilidad interanual) y `sev_score` (estacional) | CC BY 4.0 (World Resources Institute) | `etl/agua.py` |
| MIVAU, Boletín Estadístico | `suelo_precio/` | Precio medio del m² de suelo urbano por provincia (año 2023) | Reutilización de información del sector público, con cita del Ministerio de Vivienda y Agenda Urbana | `etl/socioeconomia.py` |
| INE, Atlas de Distribución de Renta de los Hogares (tablas 30832 y 30824) | `ine_adrh/` | Edad media, % de menores de 18 y de 65 o más y renta neta por persona de cada municipio (2024); solo las filas municipales | Reutilización libre citando al INE | `etl/demografia.py` |
| SEPE, paro registrado por municipios | `sepe/` | Parados registrados de cada municipio y mes (2025) | Datos abiertos del SEPE, con cita | `etl/demografia.py` |
| MITECO, SNCZI, láminas de inundación T = 100 años | `snczi/` | % de superficie inundable de cada municipio. **Descarga manual** (el portal pide CAPTCHA): `laminasPB-q100.zip` y `laminasCanarias-q100.zip` | Uso libre citando la autoría de MITECO | `etl/inundacion.py` |

Notas:

- La URL del MIVAU en `suelo_precio/_meta.json` es una captura de la Wayback Machine (septiembre de 2024) porque el portal oficial no sirve el XLS a clientes automáticos; el ETL prueba antes la URL oficial.
- Los servidores públicos de Overpass se saturan: la primera descarga puede tardar y se reintenta con esperas crecientes.
- No hay fuente abierta del precio del suelo industrial ni del precio local del agua: se usan el suelo urbano por provincia y el coste nacional del agua.

## Referencias citadas y no descargadas

| Referencia | Uso | Enlace |
|---|---|---|
| Turner & Townsend, *Data Centre Construction Cost Index 2025* | Calibración del coste por MW del modelo de costes M2: Madrid 10,0 US$/W, unos 8,9 M€/MW con ~1,12 US$/€; los mercados europeos van de unos 8 a 13 US$/W (base del rango del Monte Carlo) | <https://reports.turnerandtownsend.com/data-centre-construction-cost-index-2025/data-centre-cost-trends> |

Solo se cita la cifra publicada; no hay descarga ni datos de la consultora en el repositorio.

## Fuentes descargadas por Arnau Higueras y no integradas

Se descargaron el 15-11-2026 para estudiar la conectividad, pero no entran en la puntuación ni se descargan con `python -m cpd descargar`. Se conservan aquí para trazabilidad.

| Fuente | Contenido | Licencia | Motivo de no integrarla |
|---|---|---|---|
| CNMC, test de velocidad | ~580.000 mediciones con código INE | CC BY-SA 4.0 | Cubre solo entre 1.500 y 3.300 municipios al mes: no da una cifra para los 8.132 |
| Ookla Open Data | Velocidad por celda de ~600 m | CC BY-NC-SA 4.0 (no comercial) | Licencia restrictiva y requiere asignar celdas a municipios |
| TeleGeography | Puntos de amarre de cables submarinos | Reutilización con cita | Se sustituyó por la distancia al IXP |
| CNMC, series provinciales y nacionales | Líneas, ingresos y tráfico | CC BY-SA 4.0 | Sin desglose municipal |
| CATNIX | Tarifas de puertos del punto neutro de Cataluña | Página pública | Solo informativa |

## Lo que no se ha podido obtener

- Cobertura por operador y municipio: la CNMC solo publica el desglose por operador a nivel provincial.
- Serie de tráfico de los puntos neutros: DE-CIX rechaza las descargas automáticas, CATNIX solo publica imágenes y ESpanix no publica datos.
- Tarifas de ESpanix y DE-CIX, y precios mayoristas regulados de circuitos de Telefónica (anexos en PDF).
- Capacidad de acceso de la red eléctrica en los nudos (REE): hoy solo se mide la distancia a la subestación.

## Licencias

Cada fuente se usa respetando su licencia, que se cita en la tabla anterior. Las licencias de INE, ministerios, Eurostat, PeeringDB y BOE son de reutilización con cita de la fuente; las condiciones exactas de cada una están pendientes de revisar antes de la entrega.
