# Preguntas y variables del enunciado

Esta página cruza el enunciado con lo que hace la plataforma: qué preguntas responde y dónde, qué características del CPD se pueden configurar y qué variables del territorio se han medido. Lo que no se ha podido cubrir aparece también, con su motivo.

**Leyenda:** ✅ cubierto · 🔶 cubierto en parte o de forma indirecta · ❌ no cubierto

## Las ocho preguntas del simulador { #preguntas }

| Pregunta del enunciado | | Dónde se responde | Respuesta con los datos actuales |
|---|---|---|---|
| ¿Qué municipios son los más adecuados? | ✅ | Mapa, ficha y ranking del [dashboard](../manual/dashboard.md); [nota de viabilidad](../objetivos/modelos.md#nota) | Para un CPD grande, la periferia bien comunicada de **Madrid** (Tres Cantos, Colmenar Viejo) y del **Llobregat** en Barcelona. Ver las [conclusiones](../conclusiones.md#respuestas) |
| ¿Qué impacto tendrá el CPD sobre los recursos locales? | ✅ | Ficha: energía y agua al año, plantilla, parcela; simulador: peso en la demanda de su comunidad y en la punta nacional | Un CPD de 50 MW consume unos 430-490 GWh al año: alrededor del 1-2 % de la demanda de Cataluña o de Madrid y mucho más en una comunidad pequeña |
| ¿Existe suficiente disponibilidad energética? | 🔶 | Dimensión de energía (distancia a subestaciones de 220 y 400 kV, peso en la red de la comunidad), avisos de encaje, [previsión de la punta](../objetivos/modelos.md#prevision) | Se mide la cercanía a la red de transporte y el peso sobre la demanda, no la capacidad libre de cada nudo, que REE no publica en abierto |
| ¿Existe riesgo hídrico? | ✅ | Dimensión de agua (estrés actual y a 2050, sequía, variabilidad), aviso de riesgo hídrico con refrigeración evaporativa, requisito de WUE máximo | El centro y el sureste peninsular tienen estrés alto; con refrigeración por aire o inmersión el CPD casi no consume agua |
| ¿Cómo evolucionará la demanda eléctrica en los próximos 10 años? | ✅ | Simulador: demanda nacional a 10 años con y sin el CPD; [previsión de consumo](../objetivos/modelos.md#prevision) | Estable, en torno a **265 TWh al año**, con un intervalo del 90 % que se abre hasta 213-330 TWh en 2035 |
| ¿Cuál será el coste operativo esperado? | ✅ | Ficha: OPEX del año 1 y a lo largo de la vida útil, con intervalo; [modelo de costes](../objetivos/modelos.md#costes) | Un hyperscale de 100 MW: unos **131 M€ el primer año** (mediana de los municipios), tres cuartas partes en energía |
| ¿Cuál será el retorno de inversión estimado? | ✅ | Ficha: ROI en la vida útil y años de recuperación, con el ingreso por kW editable | Con un ingreso de 220 €/kW/mes, un CPD de 50 MW en Tres Cantos recupera la inversión en unos 11 años (ROI del 40 % en 15 años) |
| ¿Qué zonas presentan menor riesgo regulatorio o ambiental? | 🔶 | Dimensiones de agua y suelo (sismicidad NCSR-02), contexto del municipio (zona inundable), avisos de encaje | El riesgo ambiental se mide (agua, sismo, inundación preparada); el **regulatorio** (licencias, moratorias) no tiene datos abiertos homogéneos |

## Características del CPD (parámetros de entrada) { #variables-cpd }

| Grupo | Variable del enunciado | | Cómo se usa en Emplaza |
|---|---|---|---|
| Infraestructura | Superficie construida (m²) | 🔶 | Se calcula a partir de la potencia (edificio y parcela en la ficha) |
| | Número de salas técnicas | ❌ | No cambia la ubicación ni el coste en un modelo paramétrico |
| | Número de racks | 🔶 | Se calcula a partir de la potencia y la refrigeración |
| | Número de servidores | 🔶 | Se calcula a partir del número de racks |
| | Potencia TI instalada (MW) | ✅ | Entrada principal |
| | Capacidad de almacenamiento (PB) y de proceso (TFLOPS) | ❌ | Dependen del equipo TI, no del emplazamiento |
| | Nivel de redundancia (Tier I-IV) | ✅ | Entrada; sube el coste por MW |
| Consumo energético | Consumo anual previsto (MWh) | ✅ | Resultado: potencia × carga × PUE corregido por el clima × 8.760 h |
| | Potencia máxima demandada | ✅ | Resultado: potencia TI × PUE (simulador) |
| | PUE | ✅ | Entrada; toma el valor típico de la refrigeración y se corrige con el clima del municipio |
| | Porcentaje de energía renovable requerida | ✅ | Requisito: excluye las comunidades por debajo del mínimo |
| | Producción fotovoltaica propia | 🔶 | La admite el modelo de costes (`fv_mwp`) desde Python; no está en el dashboard |
| | Producción eólica propia | ❌ | No se ha modelado |
| Consumo de agua | Litros al día para refrigeración | ✅ | Resultado: agua al año según el WUE |
| | Tipo de refrigeración (aire, evaporativa, adiabática, inmersión) | ✅ | Entrada; cambia el PUE, el WUE y los avisos |
| | WUE | ✅ | Se calcula con la refrigeración y el calor del municipio; también como requisito máximo |
| Conectividad | Tráfico medio y pico (Gbps), operadores requeridos | ❌ | No hay datos abiertos de capacidad por municipio con los que cruzarlos |
| | Latencia máxima admisible | ✅ | Requisito: estima la latencia al punto neutro más cercano |
| Aspectos económicos | Inversión inicial | ✅ | CAPEX con intervalo del 90 % |
| | Costes operativos esperados | ✅ | OPEX anual y de toda la vida útil |
| | Vida útil prevista | ✅ | Entrada (5-30 años) |
| | Personal necesario | ✅ | Resultado: plantilla según la potencia |

## Variables del entorno territorial { #variables-territorio }

| Bloque | Variable del enunciado | | Indicador en Emplaza (fuente) |
|---|---|---|---|
| Demografía | Población, densidad, evolución | ✅ | Población, densidad y crecimiento a 10 años (INE); población a 50 km |
| | Tasa de envejecimiento | ✅ | % de 65 años o más y edad media (INE, Atlas de Distribución de Renta) |
| | Tasa de desempleo | ✅ | Paro registrado y su % sobre la población de 18 a 64 años (SEPE) |
| | Nivel educativo | 🔶 | % con estudios superiores, por comunidad (INE) |
| Energía | Producción disponible, consumo municipal, capacidad de la red | 🔶 | Demanda por comunidad (REE); el consumo municipal y la capacidad por nudo no son públicos |
| | Subestaciones cercanas | ✅ | Distancia a la subestación de 220 y 400 kV (OpenStreetMap) |
| | Capacidad de transporte | 🔶 | Se aproxima con la tensión de la subestación más cercana |
| | Porcentaje de renovables | ✅ | % renovable de la comunidad (REE) |
| Agua | Disponibilidad, estrés hídrico, sequías | ✅ | Estrés actual y a 2050, riesgo de sequía, variabilidad (WRI Aqueduct) |
| | Consumo municipal, embalses, calidad del agua | ❌ | Sin una fuente homogénea para los 8.132 municipios |
| Clima | Temperatura media y máxima, días de calor extremo | ✅ | Grados-día de refrigeración, días ≥ 35 °C, máxima absoluta (AEMET, 831 estaciones) |
| | Humedad relativa y viento | ✅ | Humedad media, viento medio y racha máxima (AEMET) |
| Telecomunicaciones | Fibra óptica | ✅ | Cobertura FTTH, de 100 Mbps y de 1 Gbps (SETID) |
| | Puntos neutros y distancia a nodos | ✅ | Distancia al punto neutro más cercano (PeeringDB) |
| | Troncales y cobertura 5G | ❌ | La CNMC no publica el desglose municipal |
| Transporte | Autopistas, puertos, aeropuertos | ✅ | Distancia a la salida de autovía, al puerto y al aeropuerto con vuelos regulares (OpenStreetMap, OurAirports) |
| Suelo | Precio del suelo industrial | 🔶 | Precio del suelo urbano de la provincia con un factor (MIVAU) |
| | Disponibilidad de parcelas | 🔶 | % de suelo industrial del término y % de terreno llano (OpenStreetMap, Copernicus) |
| | Calificación urbanística | ❌ | No hay un mapa nacional abierto y homogéneo |
| | Riesgo de inundación | 🔶 | % de superficie inundable a 100 años (SNCZI); preparado, a falta de una [descarga manual](../manual/datos.md#inundacion) |
| | Riesgo sísmico | ✅ | Aceleración sísmica básica de la norma NCSR-02 (BOE) |
| Impacto socioeconómico | Empleo generado | ✅ | Plantilla del CPD |
| | Inversión inducida, PIB municipal, atracción empresarial | 🔶 | Renta por persona (INE) como contexto; el PIB municipal no se publica |
| Impacto ambiental | Consumo energético e hídrico adicional | ✅ | Energía y agua al año y peso del CPD sobre la red |
| | Huella de carbono y emisiones indirectas | ✅ | CO₂ al año con el mix de la comunidad |
| | Ocupación del suelo | ✅ | Parcela necesaria (m²) |

Los detalles de cada fuente (organismo, licencia, fechas y cómo se descarga) están en el [informe de origen de datos](../02_origen_datos.md).
