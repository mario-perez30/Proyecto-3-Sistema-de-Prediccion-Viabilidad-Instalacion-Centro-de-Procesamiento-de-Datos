> 🌐 [Castellano](../01_especificacion.md) · [English](../en/01_especificacion.md) · **Català**

# 1. Especificació del projecte

## 1.1 Context

El creixement de la computació al núvol i de la intel·ligència artificial està multiplicant la construcció de Centres de Processament de Dades (CPD). Triar on instal·lar-los és una decisió estratègica: un CPD de gran capacitat consumeix tanta electricitat com una ciutat mitjana, necessita aigua per refrigerar-se, connectivitat de baixa latència i sòl industrial, i opera durant 15-20 anys.

Una empresa tecnològica vol construir un CPD de gran capacitat a Espanya i necessita una eina que analitzi i predigui la **viabilitat de cada municipi** a partir de dades públiques.

## 1.2 Definició del problema

Seguint la guia *Cómo abordar un proyecto en IA*:

| Element | Definició |
|---|---|
| **Objectiu del sistema** | Donar a cada municipi espanyol una nota de viabilitat d'1 a 10 (calculada des d'una puntuació 0-100) per a un CPD amb unes característiques donades, i preveure com evolucionaran a curt i mitjà termini els factors que determinen la seva sostenibilitat operativa (demanda elèctrica, preu de l'energia, recursos). |
| **Condicions inicials** | Característiques del CPD (potència TI, PUE, refrigeració, trànsit, inversió…) i dades territorials heterogènies repartides en desenes de fonts públiques amb formats, granularitats i períodes diferents. |
| **Condicions finals** | L'usuari obté: un rànquing de municipis amb la seva puntuació i la seva justificació per factor; previsions a 10 anys de demanda i preu elèctric amb intervals de confiança; i el cost operatiu i el retorn de la inversió estimats per a l'escenari triat. |

## 1.3 Objectius específics

| Nº | Objectiu de l'enunciat | Com es cobreix |
|---|---|---|
| 1 | Identificar i recopilar fonts | Catàleg de fonts ([informe 2](02_origen_datos.md)) i descàrregues automàtiques |
| 2 | Processos ETL | Mòdul `cpd.etl`: extracció amb memòria cau, transformació i càrrega |
| 3 | Netejar, transformar i validar | Normalització de dates i zones horàries, agregacions, informe de qualitat |
| 4 | Data Lake i Data Warehouse | Zones `raw` i `processed` + DuckDB en estrella ([informe 3](03_almacenamiento.md)) |
| 5 | Anàlisi exploratòria | [Informe 4](04_analisis_datos.md) |
| 6 | Correlacions territorials | Informe 4 (indicadors territorials a 4.11) |
| 7 | Models de Machine Learning | Gradient boosting per al curt termini i classificador de validació amb CPD reals (4.13) |
| 8 | Simulador d'escenaris | Paràmetres del CPD → consum, cost i pes sobre la xarxa |
| 9 | Dashboards | [Informes 5 i 6](05_visualizacion.md) |
| 10 | Sèries temporals | Holt-Winters (consum) i AR(1) amb reversió a la mitjana (preu) a 10 anys, amb intervals |

## 1.4 Abast i mòduls

El projecte es divideix en mòduls amb responsable propi que s'integren en un únic paquet Python (`cpd`):

| Mòdul | Pregunta de l'enunciat que respon | Responsable |
|---|---|---|
| **Consum elèctric** | Com evolucionarà la demanda elèctrica en els propers 10 anys? Quin impacte tindrà el CPD sobre els recursos locals? | Mario Pérez |
| **Preu de l'electricitat** | Quin serà el cost operatiu esperat? (l'energia és entre el 40 % i el 60 % de l'OPEX d'un CPD) | Mario Pérez |
| **Connectivitat** | Hi ha fibra, punts neutres i baixa latència? | Arnau Higueras |
| **Xarxa elèctrica, relleu, sismicitat i aigua** | Hi ha subestació a prop? Terreny pla i sense risc sísmic? Existeix risc hídric? | Arnau Higueras |
| **Costos CAPEX i OPEX** | Quant costa construir i operar un CPD a cada municipi? | Arnau Higueras |
| **Validació amb CPD reals** | Expliquen els indicadors on és el mercat? | Arnau Higueras |
| Sòl, riscos i demografia | Quines zones tenen menys risc ambiental i més personal? | Arnau Higueras |
| Puntuació, simulador i dashboard | Quins municipis són els més adequats? Quin serà el retorn de la inversió? | Comú |

## 1.5 Requisits funcionals

| ID | Requisit | Prioritat | Estat |
|---|---|---|---|
| RF-01 | Descarregar automàticament la demanda elèctrica diària nacional des de 2011 | Alta | Fet |
| RF-02 | Descarregar la demanda mensual per comunitat autònoma des de 2015 | Mitjana | Fet |
| RF-03 | Descarregar el preu horari del mercat diari i el PVPC des de 2014 | Alta | Fet |
| RF-04 | Desar les respostes originals (zona bruta) i no repetir descàrregues de períodes tancats | Alta | Fet |
| RF-05 | Validar la qualitat de cada taula (duplicats, buits, nuls, rangs) i generar un informe | Alta | Fet |
| RF-06 | Carregar les dades netes en un Data Warehouse consultable amb SQL | Alta | Fet |
| RF-07 | Predir la demanda diària dels propers 90 dies amb interval de confiança | Alta | Fet |
| RF-08 | Predir la demanda mensual dels propers 10 anys amb interval de confiança | Alta | Fet |
| RF-09 | Predir el preu diari i mensual de l'electricitat amb interval | Alta | Fet |
| RF-10 | Passar la previsió de preu diària a hores amb el perfil horari recent | Mitjana | Fet |
| RF-11 | Calcular el consum d'un CPD a partir de la seva potència TI, PUE i factor de càrrega, i el seu pes sobre la demanda | Alta | Fet |
| RF-12 | Calcular el cost energètic mensual del CPD en escenaris optimista, central i pessimista | Alta | Fet |
| RF-13 | Comparar cada model amb models de referència mitjançant backtesting i desar les mètriques | Alta | Fet |
| RF-14 | Oferir totes les operacions des d'una línia d'ordres | Mitjana | Fet |
| RF-18 | Descarregar la temperatura diària d'AEMET (18 estacions, des de 2011) i la seva previsió a 7 dies, i calcular una temperatura nacional ponderada per demanda | Alta | Fet |
| RF-19 | Usar la temperatura (observada i prevista) com a variable del model de consum diari | Alta | Fet |
| RF-20 | Descarregar la demanda peninsular cada 5 minuts (des de 2019) i obtenir la demanda horària, la punta i la previsió oficial de REE | Alta | Fet |
| RF-21 | Predir la potència punta diària (30 dies) i mensual (10 anys), comparar-la amb la previsió de REE i calcular el pes d'un CPD sobre la punta | Alta | Fet |
| RF-15 | Nota de viabilitat 1-10 per municipi (des d'una puntuació 0-100) | Alta | Fet (set dimensions: clima, energia, connectivitat, talent, transport, sòl i aigua; nota en mitjos punts i rang de llocs si canvien els pesos) |
| RF-22 | Integrar els 8.132 municipis de l'INE amb població, superfície i coordenades | Alta | Fet |
| RF-23 | Calcular el clima recent de cada municipi amb totes les estacions d'AEMET | Alta | Fet |
| RF-24 | Excloure municipis per condicions mínimes i explicar el punt fort i el feble de cadascun | Mitjana | Fet |
| RF-25 | Validar la puntuació amb els CPD existents (PeeringDB) | Mitjana | Fet |
| RF-26 | Tenir en compte l'accessibilitat per transport (autovia i aeroport) com a factor de la puntuació, sense model predictiu | Alta | Fet |
| RF-27 | Cercar la millor ubicació dins d'una zona triada (comunitats o províncies) | Alta | Fet |
| RF-28 | Mesurar per municipi la cobertura de fibra i la distància al punt neutre més proper | Alta | Fet |
| RF-29 | Mesurar la distància a subestacions de 220 i 400 kV i a ports, el sòl industrial, el relleu, la sismicitat i l'estrès hídric de cada municipi | Alta | Fet |
| RF-30 | Calcular el CAPEX i l'OPEX d'un CPD a cada municipi, amb rang baix-central-alt i avisos d'encaix | Alta | Fet |
| RF-31 | Validar amb un classificador de ML (validació espacial i SHAP) si els indicadors expliquen on hi ha CPD | Mitjana | Fet (amb el clima; la seva probabilitat es mostra com a «semblança al mercat», decisió I17) |
| RF-32 | Mapa de municipis clicable amb fitxa de puntuació i costos | Alta | Fet |
| RF-16 | Dashboard interactiu amb simulador d'escenaris | Alta | Fet (pàgina única amb mapa, fitxa, rànquing i simulador) |
| RF-17 | Estimació del retorn de la inversió | Mitjana | Fet (ROI i anys de recuperació a la fitxa, decisió I16) |
| RF-33 | Requisits del CPD (renovable mínima, latència màxima i WUE màxim) que exclouen municipis, amb avís si no en queda cap | Mitjana | Fet (decisió I20) |
| RF-34 | Interfície en castellà, anglès i català | Baixa | Fet (decisió I14) |
| RF-35 | Dashboard utilitzable després de clonar, sense claus ni descàrregues | Alta | Fet (decisió I29) |
| RF-36 | Web de documentació amb manual d'ús, enllaços entre termes i pàgina del vídeo | Alta | Fet (decisió I31) |

## 1.6 Requisits no funcionals

| ID | Categoria | Requisit |
|---|---|---|
| RNF-01 | Reproductibilitat | Tot el pipeline es regenera des de zero amb ordres documentades; els models usen llavors fixes. |
| RNF-02 | Mantenibilitat | Codi en un paquet amb mòduls separats (ETL, emmagatzematge, variables, models); funcions principals documentades. |
| RNF-03 | Qualitat | Tests automàtics (pytest) i comprovació d'estil (ruff) a cada Pull Request mitjançant GitHub Actions, en Python 3.11, 3.12 i 3.13. |
| RNF-04 | Rendiment | Una consulta analítica sobre tot l'històric horari (més de 100.000 files) respon en menys d'1 s gràcies a DuckDB i Parquet columnar. |
| RNF-05 | Robustesa | Les descàrregues reintenten amb espera exponencial i fallen amb un missatge clar; la memòria cau permet reprendre. |
| RNF-06 | Portabilitat | Funciona a Windows, Linux i macOS sense servidor de base de dades. |
| RNF-07 | Escalabilitat | L'emmagatzematge columnar i el trossejament de les descàrregues permeten afegir fonts i anys sense canviar l'arquitectura. |
| RNF-08 | Seguretat i privacitat | Només s'usen dades públiques i agregades (sense dades personals, conforme al RGPD); les credencials (clau d'AEMET) van a `.env`, fora del control de versions, i mai es mostren als registres. |
| RNF-09 | Transparència | Cada predicció va acompanyada del seu interval de confiança i de les mètriques de validació davant de models de referència. |
| RNF-10 | Llicències | Es respecta i cita la llicència de cada font (CC BY 4.0 de REE, etc.). |

## 1.7 Casos d'ús

| ID | Actor | Cas d'ús | Resultat |
|---|---|---|---|
| CU-01 | Analista de dades | Actualitzar les dades | Executa `python -m cpd descargar`; es descarreguen només els períodes nous i es valida la qualitat. |
| CU-02 | Analista de dades | Reentrenar els models | Executa `python -m cpd entrenar consumo` / `precio`; obté les mètriques davant dels models de referència i les previsions noves. |
| CU-03 | Responsable d'expansió | Conèixer l'evolució de la demanda | Consulta la previsió a 10 anys amb el seu interval. |
| CU-04 | Responsable d'expansió | Estimar el cost elèctric d'un CPD de X MW | Introdueix potència TI, PUE i factor de càrrega i obté el cost anual en tres escenaris. |
| CU-05 | Responsable d'expansió | Comparar municipis | Ordena els municipis per puntuació de viabilitat. |
| CU-06 | Responsable d'expansió | Consultar un municipi al mapa | Fa clic i en veu la puntuació, el desglossament per dimensió i el CAPEX i l'OPEX del CPD configurat. |

## 1.8 Arquitectura

```
                    ┌────────────────────── Fuentes externas ──────────────────────┐
                    │  REE (demanda, precios)  INE  CNMC  SETELECO  PeeringDB ...   │
                    └──────────────────────────────┬────────────────────────────────┘
                                                   │  cpd.etl  (extracción con caché y reintentos)
                                                   ▼
   Data Lake ┌─ data/raw/        zona bruta: respuestas originales (JSON, CSV, XLSX)
             └─ data/processed/  zona refinada: tablas limpias y validadas (Parquet)
                                                   │  cpd.warehouse
                                                   ▼
   Data Warehouse   data/warehouse/cpd.duckdb  (modelo en estrella)
                                                   │
                     ┌─────────────────────────────┼─────────────────────────────┐
                     ▼                             ▼                             ▼
           cpd.features (variables)      cpd.models (consumo, precio)    puntuación / simulador
                                                   │
                                                   ▼
                                 models/  (modelos, métricas, previsiones)
                                                   │
                                                   ▼
                                    CLI (python -m cpd)  ·  Dashboard
```

### Model de coneixement i inferència

- **Coneixement**: les dades històriques del Data Warehouse més coneixement expert codificat com a variables (festius, ponts, esdeveniments excepcionals com el confinament o la crisi del gas, fórmules físiques del consum d'un CPD: potència × PUE × hores).
- **Aprenentatge**: supervisat. Gradient boosting d'arbres de decisió per al curt termini; suavitzat exponencial (consum) i un model autoregressiu amb reversió a la mitjana (preu) per al llarg termini.
- **Inferència**: predicció recursiva (cada dia predit alimenta el següent) i simulació de trajectòries per als intervals.
- **Incertesa**: totes les previsions porten un interval del 90 %. En el curt termini es calibra amb els errors reals del backtesting; en el llarg termini s'obté simulant 1.000 trajectòries del model.
- **Avaluació**: validació temporal amb origen mòbil i comparació obligatòria amb models ingenus (un model només s'accepta si els millora).

## 1.9 Tecnologies

| Capa | Tecnologia | Motiu |
|---|---|---|
| Llenguatge | Python 3.11+ | Estàndard en ciència de dades |
| Dades | pandas, PyArrow (Parquet) | Taules en memòria i emmagatzematge columnar comprimit |
| Data Warehouse | DuckDB | Base de dades analítica embeguda, sense servidor, SQL estàndard |
| Machine Learning | scikit-learn | `HistGradientBoostingRegressor` |
| Sèries temporals | statsmodels | Holt-Winters i SARIMAX amb intervals de confiança |
| Calendari | holidays | Festius nacionals d'Espanya |
| Visualització | matplotlib, Plotly, Streamlit | Informes i dashboard |
| Geodades | GeoPandas, Shapely, rasterio | Contorns municipals, distàncies i pendent |
| Explicabilitat | SHAP | Contribució de cada variable al classificador de validació |
| Mapa | pydeck (deck.gl) | 8.132 polígons amb WebGL i selecció per clic |
| Qualitat | pytest, ruff, GitHub Actions | Tests, estil i CI |
| Documentació | MkDocs Material | Web de documentació amb cercador, versionada amb el codi |
