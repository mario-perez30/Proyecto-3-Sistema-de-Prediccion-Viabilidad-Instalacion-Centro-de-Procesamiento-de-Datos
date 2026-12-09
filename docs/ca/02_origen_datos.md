> 🌐 [Castellano](../02_origen_datos.md) · [English](../en/02_origen_datos.md) · **Català**

# 2. Informe d'origen de dades

Aquest informe documenta d'on surt cada dada, com s'obté, amb quina freqüència s'actualitza i sota quina llicència s'usa.

## 2.1 Electricitat: Red Eléctrica de España (REData)

| Atribut | Valor |
|---|---|
| Organisme | Red Eléctrica de España (grup Redeia), operador del sistema elèctric |
| Accés | API REST pública `https://apidatos.ree.es/es/datos/...`, sense clau |
| Format | JSON (`included[].attributes.values[] = {value, percentage, datetime}`) |
| Llicència | Reutilització lliure amb citació de la font (Red Eléctrica / REData) |
| Actualització | Diària. La demanda del dia anterior es publica a primera hora; el preu del dia següent, després de la casació del mercat (~13:00) |
| Codi | `src/cpd/etl/ree_client.py`, `src/cpd/etl/electricidad.py` |

### Conjunts descarregats

| Taula | Recurs de l'API | Granularitat | Període | Unitat |
|---|---|---|---|---|
| Demanda nacional | `demanda/evolucion` | Diària | 2011 → ahir | MWh |
| Demanda per CCAA | `demanda/evolucion` amb `geo_limit=ccaa&geo_ids=<id>` | Mensual | 2015 → darrer mes | MWh |
| Demanda peninsular en temps real (real i prevista per REE) | `demanda/demanda-tiempo-real` | Cada 5 minuts, agregada a hores (mitjana i punta). Un mes per consulta | 2019 → ahir | MW |
| Preu del mercat diari (spot) | `mercados/precios-mercados-tiempo-real` | Horària (quartohorària des de l'1-10-2025) | 2014 → ahir | €/MWh |
| PVPC (tarifa regulada) | `mercados/precios-mercados-tiempo-real` | Horària | 2014 → ahir | €/MWh |

### Límits de l'API i com es resolen

L'API limita el període de cada consulta segons la granularitat: una consulta horària no pot passar d'un mes i una de diària no pot passar d'un any. Si se'n demana més, retorna un error genèric ("Los datos solicitados no están disponibles"). El client:

1. **Trossetja** el període en anys (diari i mensual) o mesos (horari), alineats amb el calendari.
2. **Reintenta** cada consulta fins a 4 vegades amb espera exponencial (1, 2, 4, 8 s).
3. **Desa** cada resposta a `data/raw/ree/<recurso>/<inicio>_<fin>_<granularidad>.json`. Els trossos de períodes tancats no es tornen a demanar; el tros que conté la data actual sí, perquè encara canvia.

### Identificadors de comunitat autònoma (`geo_ids`)

Andalucía 4 · Aragón 5 · Cantabria 6 · Castilla-La Mancha 7 · Castilla y León 8 · Cataluña 9 · País Vasco 10 · Principado de Asturias 11 · Ceuta 12 · Comunidad de Madrid 13 · Navarra 14 · Comunitat Valenciana 15 · Extremadura 16 · Galicia 17 · Illes Balears 18 · Canarias 19 · La Rioja 20 · Región de Murcia 21 · Melilla 8745.

### Particularitats detectades

- **Zona horària**: l'API retorna dates amb desfasament (`+01:00` a l'hivern i `+02:00` a l'estiu). Es converteixen a UTC per tenir una clau única per hora i a hora local de Madrid per a l'anàlisi. L'últim diumenge d'octubre té 25 hores i el de març, 23.
- **Mercat quartohorari**: des de l'1 d'octubre de 2025 el mercat diari casa cada 15 minuts. Per tenir una sèrie homogènia des de 2014 es calcula la mitjana horària dels quatre quarts d'hora.
- **Demanda cada 5 minuts**: només existeix des del 01-01-2019. Uns 11 dies tenen 18 hores sense lectures a la mateixa font; es deixen com a buits. L'apagada del 28-04-2025 es conserva com a dada real.
- **Melilla sense dades**: l'API retorna sempre un error 502 per a la demanda de Melilla (`geo_id` 8745). L'ETL ho registra com a avís i continua amb les altres 18 comunitats i ciutats autònomes.
- **Preus nuls i negatius**: des de 2024 són freqüents les hores amb preu 0 o negatiu (unes 800-950 a l'any) per excés de producció solar i eòlica. Són dades reals i no s'eliminen, però impedeixen usar logaritmes o l'error percentual (MAPE) als models de preu diari.

## 2.2 Temperatura: AEMET OpenData

| Atribut | Valor |
|---|---|
| Organisme | Agencia Estatal de Meteorología (AEMET) |
| Accés | API REST `https://opendata.aemet.es/opendata/api/...` amb **clau gratuïta** (`AEMET_API_KEY` a `.env`) |
| Format | JSON en dos passos: la consulta retorna una URL temporal amb les dades. Nombres amb coma decimal |
| Llicència | Reutilització amb citació de la font ("© AEMET") |
| Límits | 6 mesos per consulta de dades diàries; unes poques peticions per minut (HTTP 429) |
| Codi | `src/cpd/etl/aemet.py` |

| Taula | Recurs | Contingut | Període |
|---|---|---|---|
| Temperatura per estació | `valores/climatologicos/diarios/datos/.../estacion/<lista>` | Temperatura mitjana, màxima i mínima diària de 18 estacions (una per comunitat: l'aeroport o l'observatori de la capital) | 2011 → fa ~2 dies |
| Temperatura nacional | Calculada | Mitjana diària ponderada per la **demanda elèctrica de cada comunitat**, més graus-dia de fred i de calor | Ídem |
| Previsió | `prediccion/especifica/municipio/diaria/<INE>` | Màxima i mínima dels propers 7 dies al municipi de cada estació | Propers 7 dies |

Estacions usades: Sevilla Aeropuerto (AN), Zaragoza Aeropuerto (AR), Santander Aeropuerto (CB), Toledo (CM), Valladolid (CL), Barcelona Aeropuerto (CT), Bilbao Aeropuerto (PV), Asturias Aeropuerto (AS), Ceuta (CE), Madrid Retiro (MD), Pamplona Aeropuerto (NC), València (VC), Badajoz Aeropuerto (EX), Santiago de Compostela Aeropuerto (GA), Palma de Mallorca Aeropuerto (IB), Gran Canaria Aeropuerto (CN), Logroño Aeropuerto (RI) i Murcia (MC).

## 2.3 Territori: INE, Eurostat GISCO, AEMET (totes les estacions), transport i PeeringDB

| Font | Fitxer o recurs | Ús | Llicència |
|---|---|---|---|
| INE | `diccionario26.xlsx` (relació de municipis) | Codi INE, nom i comunitat dels 8.132 municipis | Reutilització amb citació |
| INE | `pobmun.zip` (padró 1996-2025) | Població de 2025 i 2015 | Reutilització amb citació |
| Eurostat GISCO | `LAU_RG_01M_2024_4326.geojson` (150 MB, es descarrega una vegada) | Superfície i centroide del polígon principal de cada municipi | © EuroGeographics, amb citació |
| AEMET | Inventari i dades diàries de les 926 estacions (2023-2025), en lots de 25 | Clima recent de cada municipi (estació més propera) | © AEMET |
| PeeringDB | `api/fac?country=ES` | 69 CPD existents amb coordenades, per validar la puntuació | Reutilització amb citació |
| OpenStreetMap (API Overpass) | `telecom=data_center` i `building=data_center` (consulta del 03-12-2026) | 98 elements; els 22 a menys de 500 m d'un de PeeringDB es descarten. Amb els 69 de PeeringDB sumen 145 centres, 99 en municipis espanyols (51 municipis), per a la validació M4 (`etl/centros_datos.py`) | ODbL, © col·laboradors d'OpenStreetMap |
| OpenStreetMap (API Overpass) | Nodes `highway=motorway_junction` d'Espanya | 9.968 sortides d'autopista i autovia: distància a la més propera | ODbL, © col·laboradors d'OpenStreetMap |
| OurAirports | `airports.csv` | 42 aeroports espanyols grans o mitjans amb vols regulars: distància al més proper | Domini públic |

Els Excel de l'INE canvien la fila de la capçalera segons l'any; el lector la detecta cercant la columna `CPRO`.

Els servidors públics d'Overpass se saturen sovint. L'ETL reintenta amb esperes creixents i, si cal, usa un segon servidor. Només els consulta la primera vegada: després llegeix la còpia de `data/raw/osm`.

## 2.4 Connectivitat (mòdul d'Arnau Higueras)

El catàleg complet, amb URL i llicència de cada font, és a [`data/FUENTES.md`](../../data/FUENTES.md). Codi: `src/cpd/etl/conectividad.py`.

| Font | Contingut | Ús | Llicència |
|---|---|---|---|
| Secretaría de Estado de Telecomunicaciones (SETID), cobertura de banda ampla | % de llars de cada municipi amb FTTH, amb 100 Mbps i amb 1 Gbps en màxima demanda, juny de 2023 a 2025 (full `Municipio_%hogar`) | `cobertura_ftth`, `cobertura_100mbps`, `cobertura_1gbps` (fracció 0-1) de l'últim any amb dada (2025) | Dades obertes de l'AGE, reutilització amb citació |
| PeeringDB (`ix`, `ixfac`, `fac`) | 18 punts neutres (IXP) d'Espanya; cadascun se situa a la mitjana de les coordenades dels centres de dades on té presència | `dist_ixp_km` i `ixp_cercano`: distància en línia recta des del centroide del municipi | Reutilització amb citació |

Particularitat: PeeringDB dona als dos ESpanix de Barcelona i Madrid les coordenades d'Irueste (Guadalajara), a 66 km de Madrid i 434 km de Barcelona. Es corregeixen a mà (`CORRECCIONES_IXP`) per no falsejar la distància de 3.500 municipis.

Resultat (`data/processed/conectividad_municipios.parquet`, 8.132 files, sense nuls): mediana de cobertura FTTH del 91,6 % i d'1 Gbps del 89,9 %; 877 municipis amb menys de la meitat de llars amb fibra; mediana de 180 km a l'IXP més proper i 683 municipis a menys de 50 km d'un.

Les altres fonts de connectivitat que va descarregar l'Arnau (test de velocitat de la CNMC, Ookla, TeleGeography, sèries provincials de la CNMC) queden fora de la integració: no entren a la puntuació i la seva descàrrega no forma part de `python -m cpd descargar` (vegeu la secció 9.7).

## 2.5 Fonts pendents (resta de mòduls)

| Àrea | Font prevista | Variables de l'enunciat |
|---|---|---|
| Sòl i riscos | Cadastre | Sòl disponible (la inundació està preparada a 2.15, a falta de la descàrrega manual) |
| Xarxa elèctrica | REE (capacitat d'accés en nusos), CNMC | Capacitat de la xarxa en els nusos (avui només es mesura la distància a la subestació) |

Clima (AEMET), aigua, connectivitat, sismicitat i relleu ja estan integrats (apartats 2.2, 2.3 i 2.7 a 2.14).

## 2.6 Qualitat de les dades

Cada execució de l'ETL genera `data/processed/validacion_electricidad.json` amb, per taula: nombre de files, període, nuls per columna, duplicats, buits al calendari i valors fora de rang. Els resultats de l'última execució són a l'[informe d'anàlisi](04_analisis_datos.md#41-qualitat-de-les-dades).

## 2.7 Infraestructura elèctrica, ports i sòl industrial (OpenStreetMap)

Codi: `src/cpd/etl/infraestructura.py`. Tres consultes a l'API Overpass (ODbL), amb la mateixa política de reintents que el transport; les respostes es desen a `data/raw/osm` i no es repeteixen.

| Variable | Origen | Càlcul |
|---|---|---|
| `dist_subestacion_220kv_km`, `dist_subestacion_400kv_km` | `power=substation` | Voltatge màxim de l'etiqueta `voltage`; distància en línia recta a la subestació d'almenys 220 kV i d'almenys 400 kV més propera |
| `dist_puerto_km` | `landuse=port`, `harbour=yes` | S'exclouen per nom els ports esportius, clubs nàutics i marines |
| `pct_suelo_industrial` | `landuse=industrial` | % del terme municipal ocupat per polígons industrials, unint els solapaments i usant els contorns de GISCO en EPSG:3035 |

Resultat (8.132 files, sense nuls): mediana de 16,1 km a una subestació de 220 kV o més i de 27,0 km a una de 400 kV; 2.445 municipis a menys de 10 km de la primera; 3.998 municipis amb una mica de sòl industrial (la resta té 0 %). Limitació: OpenStreetMap és col·laboratiu i pot faltar alguna subestació o polígon.

## 2.8 Relleu: Copernicus DEM GLO-90

Codi: `src/cpd/etl/relieve.py`. Model digital del terreny de 90 m (AWS Open Data, sense registre), en 408 tessel·les d'1° x 1° que cobreixen Espanya (les que no existeixen al bucket són mar i retornen 404). Cada tessel·la es remostreja a uns 180 m i se'n calcula el pendent en % amb el mètode de Horn; l'estadística zonal usa els contorns de GISCO. Sortida: `pendiente_media_pct` i `pct_terreno_llano` (cel·les amb pendent menor del 5 %). Mediana de pendent mitjà: 7,6 %; 1.817 municipis amb almenys el 80 % del terreny pla. Llicència: Copernicus DEM, ús lliure amb atribució.

## 2.9 Sismicitat: NCSR-02 (BOE)

Codi: `src/cpd/etl/sismicidad.py`. L'annex 1 de la Norma de Construcción Sismorresistente (BOE 11-10-2002) llista els termes municipals amb acceleració sísmica bàsica `ab` de 0,04 g o més. La taula s'extreu del PDF amb `pdfplumber` i s'aparella amb l'INE per província i nom normalitzat (àlies manuals per als canvis de nom). Els municipis no llistats valen 0 g. Resultat: 2.608 municipis llistats i 5.524 amb 0 g; màxim de 0,25 g. Reutilització amb citació del BOE (Ley 37/2007).

## 2.10 Estrès hídric: WRI Aqueduct 4.0

Codi: `src/cpd/etl/agua.py`. El ZIP global d'Aqueduct 4.0 (CC BY 4.0) porta les subconques del món. S'usen l'estrès hídric actual (`bws_score`, 0-5, i la seva categoria 0-4) i l'escenari *business as usual* de 2050 (`bau50_ws_x_s`). Cada municipi rep el valor de la subconca on cau el seu centroide; si no hi ha dada o cau fora, la subconca vàlida més propera (`estres_hidrico_imputado`: 3 municipis). Resultat: mediana de 3,7 el 2025 i de 4,6 el 2050 (escala 0-5); 3.358 municipis a la categoria més alta (4).

El `bws_score` **se satura en 5** (ràtio extraccions/recurs d'1,6 o més) i empata a 1.783 municipis al màxim. Per això l'ETL afegeix camps sense topall, de la mateixa taula d'Aqueduct:

| Camp | Aqueduct | Contingut |
|---|---|---|
| `estres_hidrico_ratio` i `estres_hidrico_2050_ratio` | `bws_raw`, `bau50_ws_x_r` | Ràtio extraccions/recurs renovable, actual i a 2050 |
| `estres_hidrico_indice` i `estres_hidrico_2050_indice` | derivats | `1 + log2(ratio / 0,1)`: l'escala logarítmica d'Aqueduct sense topall (1 = 10 %, 4 = 80 %, 5 = 160 %; 0 per sota del 5 %). A Espanya va de 0 a 7,6, amb mediana de 3,7 |
| `riesgo_sequia` | `drr_score` | Risc de sequera, 0-5 |
| `variabilidad_interanual` | `iav_score` | Variabilitat interanual del subministrament, 0-5 |
| `variabilidad_estacional` | `sev_score` | Variabilitat estacional, 0-5 |

Aqueduct mesura la subconca on cau el municipi; les grans ciutats s'abasteixen d'embassaments d'altres subconques, així que el valor local pot exagerar el seu risc de subministrament (secció 4.11 de l'[informe d'anàlisi](04_analisis_datos.md)).

## 2.11 Dades per comunitat i província

| Font | Contingut | Ús | Llicència |
|---|---|---|---|
| REE (REData), `generacion/evolucion-renovable-no-renovable` | Generació renovable i no renovable de cada comunitat, darrer any complet (2025) | `pct_renovable` (`renovables_ccaa.parquet`) | CC BY 4.0, citació de REE |
| INE, taula 28191 (EAES) | Salari mitjà anual per comunitat | `salario_medio_eur`; Ceuta i Melilla s'imputen amb la mitjana nacional ponderada | Reutilització amb citació de l'INE |
| INE, taula 66018 (EPA) | % de població amb educació superior per comunitat | `pct_estudios_superiores` | Ídem |
| INE, taula 74959 | Cost unitari de l'aigua (1,09 €/m³, 2024, nacional) | `precio_agua_eur_m3` per als costos | Ídem |
| MIVAU, Boletín Estadístico | Preu mitjà del m² de sòl urbà per província (mitjana dels trimestres de l'últim any complet) | `precio_suelo_urbano_eur_m2` per als costos; Ceuta i Melilla prenen la província més propera | Reutilització d'informació del sector públic amb citació |

Codi: `src/cpd/etl/renovables.py` i `socioeconomia.py`. No hi ha font oberta del sòl industrial: s'usa el sòl urbà i els costos el corregeixen amb un factor (secció 4.12). `renovables_ccaa` té 19 files i des de la decisió I18 arriben totes 19 al magatzem (abans Melilla es perdia perquè `dim_territorio` no la incloïa).

## 2.12 Mapa de municipis

Codi: `src/cpd/etl/geometrias.py`. Parteix del mateix GeoJSON de GISCO (LAU 2024) que ja usa `municipios` i el simplifica de manera topològica (`coverage_simplify`, tolerància de 300 m en EPSG:3035, 5 decimals) perquè els veïns no tinguin buits ni solapaments. Escriu `data/processed/mapa_municipios.geojson` (8.132 polígons, uns 6 MB; límit de 15 MB) que dibuixa la pestanya «Mapa» del dashboard.

## 2.13 Demografia, renda i atur: INE (ADRH) i SEPE

Codi: `src/cpd/etl/demografia.py` → `demografia_municipios.parquet` (8.132 files; decisió I19).

| Font | Contingut | Variables | Llicència |
|---|---|---|---|
| INE, Atles de Distribució de Renda de les Llars, taula 30832 | Indicadors demogràfics per municipi, últim any (2024) | `edad_media`, `pct_menor_18`, `pct_65_mas` (envelliment) | Reutilització lliure citant l'INE |
| INE, ADRH, taula 30824 | Renda mitjana per municipi (2024) | `renta_neta_persona_eur` (8 municipis sense dada) | Ídem |
| SEPE, dades obertes, atur registrat per municipis | Aturats registrats de cada mes de 2025 | `paro_registrado` (mitjana dels 12 mesos) i `paro_registrado_pct` | Dades obertes del SEPE, amb citació |

- Els CSV de l'ADRH inclouen districtes i seccions censals i pesen uns 400 MB cadascun. En descarregar-los només es desen les files municipals (uns 35 MB): aquesta és la zona bruta que queda a `data/raw/ine_adrh`.
- No hi ha població activa per municipi, així que la taxa es calcula sobre la població de 18 a 64 anys de l'ADRH: **és un indicador d'atur registrat, no la taxa d'atur de l'EPA**. La mediana és del 6,5 %. En municipis molt petits pot superar el 100 %, perquè el SEPE assigna aturats per domicili i la població de 18 a 64 és molt baixa.
- El SEPE publica com a «<5» els municipis amb menys de 5 aturats; es pren el punt mitjà (2,5).

## 2.14 Humitat i vent: AEMET

Surten de les mateixes dades diàries de les ~900 estacions que el clima (2.3), que ja portaven la humitat relativa mitjana (`hrMedia`), la velocitat mitjana del vent (`velmedia`) i la ratxa màxima (`racha`). Moltes estacions no mesuren vent, així que cada variable es pren de l'estació més propera que la mesura amb almenys un 80 % de dies amb dada, i no de l'estació assignada per a la temperatura. Variables: `humedad_media_pct`, `viento_medio_ms` i `racha_max_ms` a `clima_municipios.parquet`.

## 2.15 Risc d'inundació: SNCZI (MITECO)

Codi: `src/cpd/etl/inundacion.py` → `inundacion_municipios.parquet`. La variable `pct_inundable_t100` és el % de la superfície del municipi dins de la làmina d'inundació de 100 anys de període de retorn, l'escenari de probabilitat mitjana que fa servir la normativa d'usos del sòl. Un 0 vol dir que no hi ha zona inundable **cartografiada**: el SNCZI només cobreix les Àrees de Risc Potencial Significatiu d'Inundació.

**Descàrrega manual.** El portal de descàrregues del MITECO demana resoldre un CAPTCHA, així que l'ETL no pot baixar els fitxers. Cal descarregar a mà `laminasPB-q100.zip` (península i Balears) i `laminasCanarias-q100.zip` des de la [pàgina de làmines d'inundació](https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/zi-lamina.html) i deixar-los a `data/raw/snczi/`. Sense ells, `python -m cpd descargar` avisa, l'indicador queda pendent i la fitxa no el mostra. Llicència: ús lliure citant l'autoria del MITECO.
