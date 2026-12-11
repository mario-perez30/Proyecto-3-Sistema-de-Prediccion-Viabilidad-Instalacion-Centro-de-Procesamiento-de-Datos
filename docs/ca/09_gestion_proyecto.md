> 🌐 [Castellano](../09_gestion_proyecto.md) · [English](../en/09_gestion_proyecto.md) · **Català**

# 9. Gestió del projecte i control de versions

## 9.1 Equip

| Membre | Usuari GitHub | Responsabilitat |
|---|---|---|
| Mario Pérez | `mario-perez30` | Predicció del consum i del preu de l'electricitat; infraestructura del repositori |
| Arnau Higueras | — | Dades territorials (connectivitat, xarxa elèctrica, relleu, sismicitat, aigua), model de costos CAPEX/OPEX, validació amb CPD reals i mapa del dashboard |

## 9.2 Repositori

https://github.com/mario-perez30/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos

```
├── .github/              CI (GitHub Actions) y plantillas de PR e issues
├── data/                 Data Lake y Data Warehouse (datos generados fuera de git)
│   └── FUENTES.md        Catálogo de fuentes
├── docs/                 Esta documentación
├── models/               Modelos, métricas y previsiones
├── scripts/              Utilidades (generación del documento Word)
├── src/cpd/              Código fuente
│   ├── etl/              Extracción, transformación y validación
│   ├── features/         Ingeniería de variables
│   ├── models/           Modelos predictivos (consumo, punta, precio)
│   ├── costes/           Modelo de costes CAPEX y OPEX
│   ├── validacion/       Validación con CPD reales (clasificador y SHAP)
│   ├── territorio.py     Une las tablas por municipio
│   ├── warehouse.py      Data Warehouse
│   └── cli.py            Línea de comandos
└── tests/                Tests automáticos
```

## 9.3 Flux de branques

Fins al 30-11-2026 es va seguir un flux tipus *Git Flow* simplificat (`feature/* → desarrollo → main`). La integració final (PR #21, 10-12-2026) va entrar directament a `main` i, des de l'11-12-2026, **`main` és la branca per defecte i l'única d'integració**; `desarrollo` es conserva sense ús com a registre històric:

```
main ──●────●────●────●────●────●─────────── versió lliurable (tot entra per Pull Request)
        ╲  ╱ ╲  ╱ ╲  ╱ ╲  ╱ ╲  ╱
ramas    ●    ●    ●    ●    ●               una branca per implementació
```

| Branca | Ús |
|---|---|
| `main` | Branca per defecte, d'integració i lliurable. Tots els PR hi apunten, sempre ha de passar la CI i els lliuraments s'etiqueten (`v1.0.0`). |
| `desarrollo` | Branca d'integració fins al 30-11-2026 (PR #1 a #19). Es conserva sense ús. |
| `feature/<tema>` | Funcionalitat nova (`feature/etl-electricidad`, `feature/prediccion-consumo`) |
| `fix/<tema>` | Correcció d'errors |
| `docs/<tema>` | Documentació |
| `chore/<tema>` | Configuració, CI, manteniment |

Regles:

1. Ningú fa push directe a `main`.
2. Cada canvi entra per **Pull Request** amb la plantilla omplerta (què canvia, com s'ha provat, checklist).
3. La **CI ha d'estar en verd** i un altre membre ha d'aprovar el PR.
4. S'integra amb *squash and merge* per mantenir un historial net i s'esborra la branca.

### Protecció de branques recomanada a GitHub

*Settings → Branches → Add branch ruleset* per a `main`:

- Require a pull request before merging (1 aprovació).
- Require status checks to pass: `Estilo (ruff)` i `Tests (Python 3.11/3.12/3.13)`.
- Block force pushes.

## 9.4 Missatges de commit

Format *Conventional Commits* en castellà: `tipo(ámbito): resumen en imperativo`.

| Tipus | Ús |
|---|---|
| `feat` | Funcionalitat nova |
| `fix` | Correcció |
| `docs` | Documentació |
| `test` | Tests |
| `refactor` | Canvi intern sense canviar el comportament |
| `chore` / `ci` | Configuració, dependències, CI |

## 9.5 Comprovacions automàtiques

| Comprovació | Eina | Quan |
|---|---|---|
| Estil i errors estàtics | `ruff check`, `ruff format --check` | Cada PR i push |
| Tests unitaris i d'integració | `pytest` (Python 3.11, 3.12, 3.13) | Cada PR i push |
| Cobertura | `pytest-cov` (informe descarregable a la CI) | Cada PR i push |
| Qualitat de les dades | Informe de validació de l'ETL | Cada descàrrega |
| Qualitat dels models | Backtesting davant de models de referència | Cada entrenament |

## 9.6 Historial d'integració

| PR | Branca | Contingut |
|---|---|---|
| 1 | `chore/estructura-repo` | Paquet, configuració, CI, plantilles, normes de contribució |
| 2 | `feature/etl-electricidad` | Client REE, ETL de demanda i preus, validació, Data Warehouse |
| 3 | `feature/prediccion-consumo` | Variables temporals, backtesting, models de consum |
| 4 | `feature/prediccion-precio` | Models de preu, perfil horari, cost del CPD |
| 5 | `docs/documentacion-entrega` | Documentació de lliurament i generador del document Word |
| 6 | `ci/acciones-node24` | Accions de la CI a versions amb Node 24 |
| 7 | `feature/temperatura-aemet` | Temperatura d'AEMET (ETL, previsió a 7 dies i model de consum) |
| 8 | `feature/etl-demanda-horaria` | Demanda horària peninsular i potència punta des de 2019 |
| 9 | `feature/modelo-punta` | Model de potència punta i comparació amb REE |
| 10 | `docs/demanda-horaria` | Documentació de la demanda horària i de la punta |
| 11 | `feature/etl-municipios` | Municipis de l'INE amb població, superfície i coordenades |
| 12 | `feature/etl-clima-municipal` | Clima recent de cada municipi amb totes les estacions d'AEMET |
| 13 | `feature/puntuacion` | Puntuació multicriteri de viabilitat i validació amb CPD reals |
| 14 | `docs/puntuacion` | Documentació de la puntuació |
| 15 | `feature/dashboard` | Dashboard Streamlit i simulador |
| 16 | `docs/dashboard` | Documentació del dashboard (buits per a la connectivitat) |
| 17 | `feature/integracion-arnau` | Integració del treball d'Arnau Higueras: ETL territorials, costos, validació, mapa i documentació |

Des del PR 7 se segueix la regla d'**una branca i un PR per implementació** (dades, model i documentació per separat). Si una branca depèn d'una altra, primer es fusiona la base i la següent es crea des de `desarrollo` actualitzat; així s'eviten les branques apilades.

## 9.7 Integració del treball d'Arnau Higueras

L'Arnau va desenvolupar al seu propi repositori (`p3-planificacion-cpd`, paquet `p3_planificacion_cpd`, capes bronze/silver/gold, YAML a `config/`, web MkDocs i `uv`) un mòdul de dades territorials, un model de costos i una validació. La integració, a la branca `feature/integracion-arnau` creada des de `desarrollo`, **adapta aquest treball a l'arquitectura de Mario** (paquet `cpd`, zones `raw` i `processed`, DuckDB, constants al codi) i descarta allò que ja estava resolt o xocava amb ella.

```mermaid
flowchart LR
    subgraph Arnau[Repositorio de Arnau]
        A1[ingesta y geo] --> A2[silver: indicadores]
        A2 --> A3[M1 nota 1-10]
        A2 --> A4[M2 costes]
        A2 --> A5[M4 validación]
        A6[M3 precio]
    end
    subgraph Mario[Plataforma cpd]
        B1[cpd.etl nuevos] --> B2[territorio.py]
        B2 --> B3[viabilidad 0-100]
        B2 --> B4[costes]
        B2 --> B5[validacion]
        B6[modelo de precio de Mario] --> B4
        B3 --> B7[dashboard: pestaña Mapa]
        B4 --> B7
    end
    A1 -. adaptado .-> B1
    A4 -. adaptado .-> B4
    A5 -. adaptado .-> B5
    A3 -. descartado .-> B3
    A6 -. descartado .-> B6
```

### Què es va adaptar

| Component d'Arnau | On queda | Canvis |
|---|---|---|
| Ingesta i neteja de connectivitat, subestacions, ports, sòl industrial, relleu, sismicitat, aigua, renovables, salari, estudis i preu del sòl | `src/cpd/etl/` (`conectividad`, `infraestructura`, `relieve`, `sismicidad`, `agua`, `renovables`, `socioeconomia`) | Un mòdul per font amb `descargar` i `ejecutar()`; escriuen `data/processed/*.parquet` amb la clau `codigo_ine` de Mario i les 8.132 files. La memòria cau i els reintents usen `cpd.etl.descargas` |
| Mapa simplificat | `etl/geometrias.py` | Mateix mètode (simplificació topològica de 300 m), partint del GeoJSON de GISCO que Mario ja descarregava |
| Unió d'indicadors (`silver/indicadores`) | `cpd/territorio.py` | Una taula per municipi que llegeixen la puntuació, els costos, la validació i el dashboard |
| Variables de les dimensions de la nota | `CRITERIOS` a `cpd/viabilidad.py` | Entren com a criteris dins de les dimensions de Mario; els pesos entre dimensions no canvien |
| M2 CAPEX i OPEX | `src/cpd/costes/` | Els supòsits de `config/costes.yaml` passen a constants amb nom; el preu elèctric és el de Mario; el PUE i el WUE usen els graus-dia de refrigeració de Mario |
| M4 validació amb CPD reals | `src/cpd/validacion/` | Paràmetres en un `dataclass`; el contrast usa la puntuació 0-100 de Mario |
| Mapa clicable i fitxa de costos | `dashboard_mapa.py`, `mapa.py`, `ficha_costes.py` | Pestanya nova «Mapa», amb el panell de costos a la barra lateral |
| Magatzem DuckDB d'Arnau | `cpd/warehouse.py` | Sis taules de fets noves dins de l'esquema en estrella de Mario |

### Què es va descartar i per què

| Descartat | Motiu |
|---|---|
| Nota de viabilitat 1-10 (M1) i els seus pesos «CPD gran» | Ja existeix la puntuació 0-100 de Mario, aprovada pel professorat; tenir dues notes confondria l'usuari. Les variables de M1 s'aprofiten com a criteris de la de Mario |
| Previsió del preu elèctric (M3) | Mario ja té un model de preu validat amb backtesting; M2 usa la seva previsió mensual |
| Municipis, població, clima (AEMET), demanda i preus de REE, sortida d'autovia i aeroport, població a 50 km | Ja els descarregava i processava Mario; no es dupliquen |
| MkDocs, `uv`, `mkdocs.yml` | La documentació oficial és la de `docs/` en Markdown amb el generador de Word; l'entorn és `pip` + `pyproject.toml` |
| Fitxers YAML de `config/` | Mario no usa YAML: els supòsits passen a constants amb nom als mòduls |
| Capes bronze/silver/gold i `data/almacen.duckdb` | Es mantenen `raw`, `processed` i `data/warehouse/cpd.duckdb` |
| Descàrregues de la CNMC, Ookla i TeleGeography | No donen una xifra per als 8.132 municipis o tenen una llicència restrictiva (vegeu `data/FUENTES.md`) |
| EDA d'Arnau (correlacions, comparació amb CPD) | Les seves xifres eren de la seva versió de les dades; cal recalcular-les amb les taules actuals (pendent) |

### Decisions de la integració

| Id | Decisió | Motiu |
|---|---|---|
| I01 | Manen l'arquitectura i les convencions de Mario | És la versió aprovada pel professorat i la que ja té CI i documentació de lliurament |
| I02 | Les variables d'Arnau entren com a criteris dins de les dimensions de Mario, sense tocar `PESOS_DIMENSION` | Es conserva la validació ja feta; connectivitat i aigua passen de pendents a calculades |
| I03 | En energia i sòl, les variables de Mario conserven la seva proporció i passen a pesar el 40 % de la dimensió | Evita que les variables noves desplacin del tot les existents |
| I04 | Si una taula territorial falta, els seus criteris s'ignoren en lloc de fallar | Permet executar la plataforma per parts i descarregar només el que es necessita |
| I05 | `cpd.territorio.cargar_indicadores()` és l'única entrada de puntuació, costos, validació i dashboard | Tots veuen les mateixes dades i s'eviten desajustaments |
| I06 | Melilla no té fila a `fact_renovables_ccaa` | `dim_territorio` de Mario no la inclou; es deixa com a millora |
| I07 | Les xifres de puntuació, costos i validació no són definitives fins a descarregar el clima (AEMET) | El PUE dels costos i una dimensió sencera de la puntuació en depenen |
| I08 | La bitàcola d'Arnau es conserva íntegra a `docs/10_bitacora_arnau.md` | Traçabilitat de decisions; no es reescriu per no perdre el motiu original |
| I09 | El consum del CPD sobre la demanda de la seva comunitat es puntua amb escala absoluta: 100 amb 0 % i 0 amb un 25 % o més (`PESO_RED_MAXIMO_PCT`) | Amb min-max, multiplicar el consum per una constant no canviava cap nota: la potència del panell no influïa en la puntuació (rànquing idèntic amb 5, 50 i 300 MW). Ara sí que influeix, tot i que poc perquè la variable pesa el 2,4 % del total (50 → 300 MW: −1,0 punts de mitjana, −2 com a màxim; el top 10 no canvia). El 25 % és un llindar raonat, no mesurat. Descartat: escala logarítmica o pujar el pes de la variable sense validar-ho |
| I10 | La validació de la nota compta cada municipi una vegada i es mesura amb ROC-AUC, interval bootstrap i una referència de població en tres conjunts: grans operadors (principal), tots i només OpenStreetMap no vistos (`cpd.fiabilidad`) | Comptant CPD, Madrid pesava tantes vegades com CPD té (percentil mitjà 91,0 per CPD davant de 88,7 per municipi) i sense referència no es veia que la població sola separa igual o millor (AUC 0,89 davant de 0,90 en grans operadors; 0,78 davant de 0,60 en no vistos). Els CPD d'OSM no s'usen per reajustar pesos. Descartat: treure la validació per percentils (la usen el dashboard i la CLI) |
| I11 | La nota que veu l'usuari és d'1 a 10 en mitjos punts (`viabilidad.calificacion`, lineal des de la puntuació 0-100) i el lloc va amb el seu rang p05-p95 si canvien els pesos (`estabilidad.anadir_a_tabla`) al rànquing i a la fitxa | L'enunciat demana una nota d'1 a 10 i entre el lloc 10 i el 50 hi ha només 3,8 punts: un decimal sobre 100 aparentava una precisió que no hi ha. La puntuació 0-100 continua a la taula, el CSV i la validació. Descartat: reescalar per percentils (la nota dependria encara més dels candidats) i arrodonir a enters (els deu primers quedarien gairebé tots empatats a 8) |
| I12 | Redisseny del dashboard: estil «Aurora» (fons fosc amb degradats violeta i cian, targetes de vidre), una sola pàgina amb portada i cinc seccions numerades, mapa en semàfor amb mode daltònic, un sol mapa amb els CPD reals com a opció i animacions només amb CSS (`cpd.estilo`) | L'usuari volia que semblés una web actual, moderna i dinàmica; es manté Streamlit pel termini de la defensa (12/12). Disseny i pla a `docs/superpowers/`. Descartats: una web a part amb API (5-7 dies i reemplaçava el dashboard), mantenir les pestanyes, les escales de color «Aurora» i «Atardecer» per al mapa, i JavaScript que toqui el DOM de Streamlit (fràgil). El centrat automàtic a la zona triada es perd amb el mapa del rànquing |
| I13 | Barra lateral amb allò essencial a la vista (mida de referència, potència TI i zona) i la resta en quatre blocs plegats (detalls tècnics, costos, filtres i pesos, amb botó per restablir-los); els peatges passen a la secció 03 i el mode daltònic al costat del mapa | Tenia 23 controls oberts alhora i calia baixar molt per arribar als pesos; els peatges només afecten el simulador. Decisió de l'usuari després de la valoració dels controls. No s'elimina cap opció ni canvia cap càlcul. Es corregeix de passada l'avís «Pendents de dades: .» que sortia buit. Queda pendent que el PUE no s'ajusta en triar la refrigeració |
| I14 | Dashboard per a l'usuari final: sense les seccions d'energia i qualitat dels models; selector d'idioma (castellà, anglès i català) amb catàleg `cpd.traducciones` i nombres en el format de cada idioma; el PUE salta al típic de la refrigeració triada (`ficha_costes.pue_de_refrigeracion`), i el PUE inicial passa d'1,3 a 1,50 (aire); CPD reals en rosa Aurora (#f472b6) amb vora blanca | Petició de l'usuari: el dashboard és per a l'usuari final, i el PUE i la refrigeració podien contradir-se (immersió amb PUE 1,3). El rosa no és al semàfor ni a viridis i es veu sobre el fons fosc, on el negre es perdia. Un test exigeix traducció a anglès i català de tot text del codi. Els desplegables traduïts porten una clau per idioma per no mostrar l'etiqueta antiga. Amb el PUE inicial d'1,50 la nota per defecte canvia lleugerament (pes del CPD a la xarxa). Descartat: traduir noms de municipis i províncies |
| I15 | Documentació traduïda a l'anglès (`docs/en/`) i al català (`docs/ca/`): els 11 documents amb el mateix nom, enllaços d'idioma a la primera línia de cadascun i al README; el Word de lliurament es continua generant només des del castellà (`generar_docx.py` salta la línia d'idiomes) | Petició de l'usuari, a joc amb el selector d'idioma del dashboard (I14). Mateixos noms de fitxer perquè els enllaços entre documents no canviïn. Els textos de la interfície fan servir els del catàleg `cpd.traducciones`. Descartat: traduir els noms de municipis, comunitats, fonts i el codi. El castellà és la versió de referència: cada canvi en un document s'ha de portar a les seves dues traduccions |
| I16 | Dashboard que respon a més preguntes de l'enunciat: la fitxa del mapa mostra el **retorn de la inversió** (ROI i anys de recuperació, amb un ingrés tot inclòs de 220 €/kW/mes editable a «Costos»), l'**energia i l'aigua a l'any** i el **dimensionament** (parcel·la, racks, servidors i plantilla); el simulador torna a mostrar la **demanda elèctrica nacional a 10 anys**, amb i sense el CPD, i el seu cost de l'energia i la seva petjada passen a ser els del model de costos (M2) | La valoració davant de l'enunciat del 08-12-2026 va trobar dues preguntes sense resposta al dashboard (demanda a 10 anys i retorn de la inversió, encara que els models les calculaven) i dos costos d'energia diferents per al mateix municipi: la fitxa sumava 18 €/MWh de peatges i corregia el PUE pel clima, i el simulador usava 0 € i el PUE nominal. Se suprimeix el camp de peatges del simulador: una sola font de veritat. L'ingrés inclou l'energia perquè l'OPEX la inclou (amb 140 €/kW/mes, el lloguer sense energia, no es recuperaria mai) |
| I17 | El dashboard mostra la **semblança al mercat** del model d'aprenentatge automàtic (M4) a la fitxa i al rànquing: el percentil de la probabilitat fora de mostra del Random Forest amb partició espacial, desada per `python -m cpd validar` a `models/validacion/probabilidad_municipios.csv` (`cpd.mercado`). La fitxa la creua amb la nota (nota ≥ 7 i semblança ≥ 90: zona consolidada; nota alta i semblança menor: possible oportunitat). La qualificació 1-10 i l'estabilitat del rànquing s'exclouen com a variables del classificador | L'enunciat demana predir la viabilitat amb aprenentatge automàtic i M4 només validava des de fora. Es mostra al costat de la nota i no barrejada amb ella perquè mesuren coses diferents (idoneïtat del lloc enfront d'ubicació del mercat, secció 4.13) i perquè la nota no supera la població davant dels CPD no usats per ajustar els pesos (secció 4.15). S'usa la probabilitat fora de mostra perquè el model no «recordi» els municipis amb què es va entrenar. En regenerar-la es va veure que la qualificació 1-10 entrava com a variable: era una fuga i es va excloure. El llindar de 90 és el que supera el 90 % dels municipis amb CPD |
| I18 | La puntuació, els costos, la validació i el dashboard llegeixen els indicadors del **Data Warehouse** (vista `vw_indicadores_municipio`) i la demanda per comunitat de `fact_demanda_mensual`. El magatzem carrega també la socioeconomia, el preu del sòl i de l'aigua i els CPD existents, i `dim_territorio` inclou les províncies i Melilla. Si el magatzem falta o és anterior a algun Parquet, s'avisa i es llegeixen els Parquet | La valoració enfront de l'enunciat va assenyalar que el magatzem en estrella no el llegia ningú i li faltaven taules. La vista reprodueix la unió que feia `cpd.territorio` amb pandas i un test comprova que donen la mateixa taula (en les dades reals, idèntiques també en tipus). La comprovació de dates evita servir dades desfasades si es regenera un Parquet sense recarregar el magatzem. En carregar-ho tot va aparèixer un error: Melilla no era a `dim_territorio` perquè les comunitats sortien només de la demanda de REE, així que perdia el seu % renovable |
| I19 | Variables noves per municipi: **humitat mitjana, vent mitjà i ratxa màxima** (AEMET, de l'estació més propera que mesura cadascuna), **edat mitjana, % de menors de 18 i de 65 o més i renda neta per persona** (INE, Atles de Distribució de Renda), **atur registrat** i el seu % sobre la població de 18 a 64 anys (SEPE) i **% de superfície inundable a 100 anys** (SNCZI, preparat a falta de la descàrrega manual). Són al magatzem, a la taula d'indicadors i en un bloc «Context del municipi» de la fitxa; **no entren a la nota ni a M4** | Eren buits de l'enunciat assenyalats a la valoració (envelliment, atur, humitat, vent, inundació). No es posen a la nota perquè els pesos es van aprovar al Gate 2 i canviar-los a pocs dies de la defensa mouria tot el rànquing sense una validació que ho avali. A M4 es van provar: el PR-AUC espacial del Random Forest va baixar de 0,274 a 0,255 i el millor model passava a ser la logística (l'atur absolut repeteix la mida urbana), així que s'exclouen amb aquest motiu. La descàrrega del SNCZI demana CAPTCHA i no s'automatitza: l'ETL avisa i l'indicador queda pendent fins que es deixin els ZIP a `data/raw/snczi` |
| I20 | Tres **requisits del CPD** a la barra lateral, que exclouen municipis: **renovable mínima** de la comunitat (%), **latència màxima** d'anada i tornada al punt neutre més proper (ms; la distància en línia recta × 1,5 de recorregut del cable, a 200 km/ms) i **WUE màxim** (L/kWh, estimat amb la refrigeració triada i la calor del municipi, el mateix càlcul que el model de costos). Buits no exclouen res, i un municipi sense la dada tampoc. Si no queda cap candidat, el dashboard avisa i diu quants municipis treu cada filtre per si sol | L'enunciat demana configurar el CPD amb els seus requisits i abans només es podia triar mida, PUE i refrigeració. Es tracten com a **filtres** i no com a pesos perquè són condicions de sí o no del client, i així la nota dels que passen no canvia. Amb 0 candidats la pàgina fallava amb un error; ara explica quin filtre relaxar. La latència és una estimació física (la ruta real del cable no es coneix), per això s'explica a l'ajuda |
| I21 | Portada només amb títol i subtítol: es treuen les tres xifres (candidats, millor nota i municipis amb CPD) i la barra de navegació fixa. El nombre de **candidats** passa a estar **just a sobre del mapa**, i els filtres d'habitants (del municipi i a 50 km) comencen a **0** | Ho va demanar l'usuari: la portada quedava recarregada i les seccions es recorren baixant. El nombre de candidats importa sobretot en mirar el mapa, que és on es veu l'efecte dels filtres. Amb els filtres a 0 es veuen tots els municipis d'entrada i cada usuari puja el mínim que necessiti. La validació M4 i la línia d'ordres mantenen els seus propis mínims (5.000 i 100.000) |
| I22 | La fitxa es compacta: nota i lloc en una fila, la semblança al mercat en una línia amb la seva lectura, sense el rang de llocs si canvien els pesos, i el radar amb marges perquè es vegin els set eixos (abans es tallava «Sòl») i sense les xifres de l'eix radial. Es treuen els **pesos de la barra lateral**: la nota fa servir sempre els del Gate 2. La taula del rànquing mostra **sempre els 150 millors**, sense «Posicions si canvien els pesos», «Prob. top 10» ni «Semblança al mercat», i es pot descarregar en CSV la dels 150 o la de tots els municipis | Ho va demanar l'usuari: calia baixar molt per veure tota la fitxa i el radar no es veia sencer. Amb pesos fixos la nota és la mateixa per a tots els usuaris i coincideix amb la validada a M4; com que ja no canvien, l'anàlisi d'estabilitat davant dels pesos continua a la memòria (secció 4.9) però deixa de calcular-se al dashboard, que va més ràpid. La semblança al mercat continua a la fitxa de cada municipi |
| I23 | Els costos del municipi triat (CAPEX, OPEX, cost de la vida útil, CO₂, partides, OPEX any a any, retorn i recursos) passen de la columna de la fitxa a **sota el mapa, a tota l'amplada**: quatre xifres en una fila, els tres gràfics en una altra i el retorn al costat dels recursos. També es treu el quadre de candidats de sobre del mapa (I21): el nombre continua als indicadors del rànquing | Ho va demanar l'usuari. A la columna estreta de la fitxa els costos obligaven a baixar molt i els gràfics quedaven petits; a tota l'amplada es llegeixen d'un cop d'ull i la fitxa de la dreta queda només amb la nota i la seva explicació |
| I24 | Mapa amb una sola vista: les **Canàries** es dibuixen desplaçades en un **requadre a baix a l'esquerra** (com als mapes de l'INE; el requadre tapa la costa del Marroc, que no s'analitza), i es treu el selector «Vista» (Península i Balears, Canàries o Espanya sencera). El mapa té un **zoom mínim** i **límits**: no es pot allunyar més enllà d'Espanya ni arrossegar per la resta del món. Els CPD reals de Canàries també es dibuixen al requadre | Ho va demanar l'usuari: es podia allunyar fins a veure el món sencer i per veure Canàries calia canviar de vista. Es fa servir el desplaçament de les geometries i no una segona vista de deck.gl perquè Streamlit controla l'estat de la vista i només n'admet una. Els límits fan servir `maxBounds` de deck.gl, que porta la versió inclosa a Streamlit 1.68; amb el zoom inicial baix, deck.gl encaixa Espanya a l'amplada de cada pantalla. Les coordenades reals no canvien a les dades: només es mouen en dibuixar |
| I25 | La taula dels **millors municipis cap a l'amplada** sense desplaçar-se a la dreta: la província va entre parèntesis al costat del municipi, les columnes tenen amplada fixa i estreta, i a la pantalla es treuen la puntuació 0-100 i els punts fort i feble (les dues descàrregues en CSV continuen portant totes les columnes). La taula de comparació del **simulador de costos** mostra noms llegibles i traduïts (Clima, Energia, Dies ≥ 35 °C, Habitants a 50 km…) en lloc dels noms interns (`nota_clima`, `dias_calor_35`…) | Ho va demanar l'usuari. La puntuació 0-100 repeteix la nota 1-10, i el punt fort i el feble són la nota més alta i la més baixa de les que ja es veuen a la fila; treure'ls era el que calia per cabre en una pantalla de 1400 px amb la barra lateral oberta. Les dues taules comparteixen una sola funció de configuració de columnes, així que els noms coincideixen |
| I26 | El projecte es diu **Emplaza** (d'*emplazar*: triar on posar una cosa), amb l'eslògan «Tria amb dades on viuran les teves dades». Logo: un pin d'ubicació violeta amb un rack de servidors a dins i llums roses (colors Aurora del dashboard). Surt a la portada del dashboard (sobre l'eslògan, que substitueix «On posar un centre de dades?»), com a icona i títol de la pestanya del navegador, i al README i a l'índex de la documentació (versió clara o fosca segons el tema de GitHub). Els fitxers són a `src/cpd/recursos/` i `docs/figuras/` | Ho va demanar l'usuari. Es va triar Emplaza davant d'Atalaya, Solar (es confon amb la fotovoltaica) i Nodo Ibérico (llarg) perquè diu el que fa la plataforma i funciona en castellà, català (*emplaçar*) i anglès (*emplacement*). La icona de la pestanya és PNG perquè Streamlit no accepta SVG com a `page_icon`; el logo de la portada va incrustat com a `data:` per no dependre de servir fitxers estàtics |
| I27 | Repàs visual de tota la pàgina (a 1280, 1400 i 1600 px i en els tres idiomes, amb comprovacions automàtiques de text tallat, superposat o desbordat): eslògan sense la «g» tallada; tooltip del mapa visible encara que surti del mapa; límits del mapa amb marge perquè el requadre de Canàries no es talli sigui quina sigui la forma del mapa; llegenda de colors sota el mapa (a sobre la tapava el botó de pantalla completa); textos de les mètriques que passen a una altra línia o s'ajusten en lloc de tallar-se amb «…»; selectors de zona amb text propi («Tota Espanya», «Totes les províncies») en lloc del «Choose options» de Streamlit; capçalera translúcida perquè el text no passi per sota del menú i sense el botó «Deploy»; marges laterals més estrets; rànquing que cap a l'amplada també a 1280 px (columnes de nota amb l'amplada del seu títol, nom del municipi complet i nota amb coma decimal); comparació del simulador transposada (municipis en columnes) i amb alçada per a totes les files | Ho va demanar l'usuari amb captures del tooltip tallat i la «g» de l'eslògan. Queda una cosa que no depèn del codi: en fer clic en un municipi, Streamlit dibuixa la resta al 40 % d'opacitat per destacar l'escollit; és un valor fix del component i no es pot canviar des de Python |
| I28 | **Llocs sense empats**: cada municipi candidat té un lloc diferent. S'ordena per la puntuació 0-100 i, si dos municipis tenen la mateixa, per ordre alfabètic del nom sense comptar accents ni majúscules (`viabilidad.ordenar_y_numerar`). Abans els empats compartien lloc (per exemple, sis municipis al 52 i el següent al 59) | Ho va demanar l'usuari: la taula mostrava molts municipis amb el mateix lloc. Es desempata dins de la mateixa puntuació 0-100 i no dins de la mateixa nota 1-10 per no perdre l'ordre que dona la puntuació: si no, el primer dels que tenen un 8,5 seria el primer de l'alfabet |
| I29 | El repositori inclou les **taules processades que llegeix el dashboard** (`data/processed/*.parquet`, el GeoJSON del mapa i un JSON de validació: uns 14 MB de dades públiques), perquè el professor l'obri després de clonar sense claus ni descàrregues. Queden fora la carpeta `pendiente/` (230 MB de tessel·les intermèdies del MDT), el magatzem DuckDB (el dashboard funciona sense ell llegint els Parquet) i el JSON brut de PeeringDB: porta 47 correus i 34 telèfons de contacte, així que el dashboard pren els mateixos 69 CPD de `cpd_existentes.parquet` quan el JSON no hi és. Comprovat clonant el repositori en una carpeta buida: el dashboard s'obre sense errors i passen els tests. La prova de velocitat del model de costos passa a un límit de 2 s amb la millor de tres mesures: amb 1 s i una sola mesura fallava al clon net (1,5 s) sense que el codi fos més lent | El professor ha de poder revisar la web sense les claus de l'equip. L'única clau (`AEMET_API_KEY`) només la fa servir la descàrrega, no el dashboard; el que faltava després de clonar eren les dades, que eren fora de git. Es va descartar pujar els 2,2 GB de dades brutes i el magatzem (no calen per al dashboard) i pujar el JSON de PeeringDB tal qual (dades de contacte de tercers) |
| I30 | Per fusionar el PR a `main` es descarta el commit `db30a51` de `main`, que actualitzava el **prototip inicial**: es fusiona `main` amb l'estratègia `ours`, de manera que queda a l'historial però els seus fitxers (dades i models del prototip, `integrate_real_data.py`, `src/etl/municipal_dataset.py`) no tornen | Aquest prototip el substitueix l'arquitectura actual (`src/cpd`), que ja integra les dades reals; mantenir-lo al costat duplicaria codi i dades. El seu canvi al `.gitignore` ja el cobreix l'actual. Es va descartar conservar els seus fitxers al costat dels nous |
| I31 | La documentació que es lliura és una **web MkDocs Material** (`mkdocs.yml`, carpeta `docs/`), que `.github/workflows/documentacion.yml` comprova amb `mkdocs build --strict` a cada PR i publica a GitHub Pages (branca `gh-pages`) a cada canvi a `main`; no el document Word. Secció principal amb l'estructura **Plantejament** (objectiu i hipòtesis H1-H6), **Objectius i tecnologies** (com es resol cada objectiu, amb què i per què), **Experiments** (què es va provar, resultats i què es queda o se'n va) i **Conclusions**, més **Manual d'ús**, **Vídeo** (amb els casos de prova i el guió, a l'espera del vídeo) i **Informes**. Els informes 01-06, 09 i 10 continuen sent la versió detallada i s'enllacen des de les seccions noves; se'n corregeixen els estats superats. Les traduccions `en/` i `ca/`, el Word i els manuals 07 i 08 queden fora de la web | Ho va demanar l'usuari: es lliura la pàgina web. Reverteix en part el descart de MkDocs d'aquesta secció (llavors el lliurament era el Word). Es reutilitzen els informes en lloc de reescriure'ls per no tenir dues versions de les mateixes xifres. Cal activar un cop *Settings → Pages* a GitHub. Descartats: actualitzar el Word (`generar_docx.py` no es toca) i traduir la web de moment |
| I32 | **Enllaços tipus Viquipèdia**: els termes de `scripts/web/terminos.yml` (uns 60: CPD, PUE, DuckDB, Holt-Winters, PR-AUC, REE…) es ressalten i s'enllacen la primera vegada que apareixen a cada pàgina a la pàgina que els explica, amb la seva definició en passar-hi el ratolí. Ho fa un *hook* de MkDocs (`scripts/web/enlaces_wiki.py`) en compilar, que també genera el glossari des del mateix fitxer. No enllaça en títols, codi, enllaços existents ni a la mateixa pàgina de destinació | Ho va demanar l'usuari. Fer-ho en compilar evita escriure a mà centenars d'enllaços que quedarien desfasats, i `mkdocs build --strict` comprova que cada destinació i àncora existeix. Descartats: les abreviatures de Markdown (donen la definició però no porten a la pàgina) i enllaçar totes les aparicions (satura el text) |
| I33 | **Manual d'ús** nou a la web (`docs/manual/`): instal·lació, dades i models des de zero (clau d'AEMET, descàrrega manual del SNCZI i pipeline en ordre), ús del dashboard amb 10 captures, línia d'ordres i Python, manteniment i desplegament, i problemes freqüents. Substitueix a la web els manuals 07 i 08. Les captures surten d'un clon net de `main` amb `scripts/web/capturas_dashboard.py` (Playwright amb l'Edge o el Chrome del sistema, sense descarregar navegadors) | Ho va demanar l'usuari: un manual que ho expliqui tot, des de descarregar les dades fins a fer servir la pàgina. Els manuals 07 i 08 tenien el pipeline en un altre ordre i textos superats. Amb un script, les captures es repeteixen quan canviï el dashboard. Descartat: captures a mà |
| I34 | **Diagrames i gràfics numerats**: 19 diagrames (Mermaid i un esquema) i 57 figures amb una llegenda «Figura N · títol», una àncora pròpia i un paràgraf que explica com llegir-los, reunits en un **índex de figures** (`informes/figuras.md`). Els numera un segon *hook* (`scripts/web/figuras.py`) a partir d'un comentari `<!-- figura: id \| títol -->` a sobre de cadascuna, en l'ordre del menú. Deu gràfics nous es calculen amb els resultats reals de `models/` (`scripts/web/graficos_web.py`) | Ho va demanar l'usuari: elements gràfics amb la seva explicació i ben indexats. Els comentaris no es veuen a GitHub, de manera que els informes s'hi llegeixen igual. Els gràfics fan servir la paleta categòrica validada per a daltonisme. Descartats: el diagrama entitat-relació de Mermaid (massa ample per llegir-lo; substituït per dues estrelles) i el cronograma de Mermaid per a la validació (text il·legible; substituït per un gràfic) |

### Decisions de la bitàcola d'Arnau que continuen vigents

Les identifica el número `D..` de [la bitàcola](10_bitacora_arnau.md).

| Grup | Decisions | Resum |
|---|---|---|
| Connectivitat | D26, D27, D46-D49, D104, D107, D108, D109 | PeeringDB per als IXP, situats a la mitjana dels seus centres de dades; corregir les coordenades d'ESpanix i no les d'IXPlay; cobertura SETID per municipi amb FTTH, 100 Mbps i 1 Gbps de l'últim any |
| Xarxa elèctrica, ports i sòl | D78-D85, D90 | OpenStreetMap via Overpass; subestacions per voltatge màxim (220 i 400 kV); ports sense esportius; sòl industrial com a % del municipi amb els solapaments units |
| Relleu i sismicitat | D58-D60, D91, D92, D95-D97, D125, D130 | Copernicus DEM GLO-90 amb pendent de Horn a ~180 m; annex 1 de la NCSR-02 aparellat per província i nom normalitzat, amb àlies manuals; trams sísmics de la norma |
| Aigua | D35, D36, D93, D94 | WRI Aqueduct 4.0 en lloc de WEI+ de l'AEMA; valor de la subconca del centroide o la més propera; estrès actual i a 2050 |
| Dades per comunitat i província | D30-D32, D50-D52, D65-D69, D101-D103 | INE (salari, estudis, cost de l'aigua), REE (renovable per comunitat) i MIVAU (preu del sòl urbà); imputació de Ceuta i Melilla |
| Costos (M2) | D06, D07, D155, D157-D163, D164, D174, D175, D177, D181 | Model paramètric *bottom-up* sense ML; compra o lloguer; connexió segons la potència; escenari de crisi tipus 2022; bandes baix-alt amb el preu inferior i superior |
| Validació (M4) | D137, D144-D151 | Etiqueta `hay_cpd`; validació espacial per comunitat amb repeticions, PR-AUC agrupat, sensibilitat sense gran ciutat i SHAP; resultat sense maquillar |
| Dashboard | D25, D178 | Mapa simplificat a 300 m; pydeck amb selecció per clic |

### Decisions de la bitàcola d'Arnau que deixen d'aplicar

| Grup | Decisions | Per què deixen d'aplicar |
|---|---|---|
| Refer el projecte, nota 1-10, pesos i M1 | D01-D03, D126-D134, D152-D154 | Substituïdes per la puntuació 0-100 de Mario |
| Configuració i eines | D10, D12-D14, D16, D20, D34, D61, D127, D180 | Depenen dels YAML de `config/`, MkDocs i `uv` |
| Capes i magatzem propis | D21-D24, D98, D100, D110-D119, D156 | Mario ja té municipis i magatzem; només s'afegeixen taules |
| Clima d'AEMET | D39-D45, D71-D75, D105, D106, D118, D120-D122 | El clima és el de Mario (`etl/aemet.py` i `clima_municipal.py`) |
| Demanda i preus de REE, municipis i població | D29, D53-D57, D63, D64 | Els descarrega Mario; l'Arnau només va aportar la quota renovable |
| Previsió del preu elèctric (M3) | D166-D173 | S'usa el model de Mario |
| EDA d'Arnau | D135, D136, D138-D143 | Cal recalcular-lo sobre les taules actuals |
| Dashboard d'Arnau | D179 | La nota es recalcula amb la puntuació de Mario i els costos amb `cpd.costes` |
