> 🌐 [Castellano](../08_manual_usuario.md) · [English](../en/08_manual_usuario.md) · **Català**

# 8. Manual d'usuari final

Aquest manual explica com usar la plataforma un cop instal·lada (vegeu el [manual d'instal·lació](07_manual_instalacion.md)).

## 8.1 Línia d'ordres

Totes les operacions es llancen amb `python -m cpd <comando>` (o `cpd <comando>`) des de la carpeta del projecte, amb l'entorn virtual activat. `python -m cpd --help` mostra l'ajuda.

| Ordre | Què fa | Quan usar-la |
|---|---|---|
| `python -m cpd descargar` | Descarrega de REE la demanda i els preus, i d'AEMET la temperatura i la seva previsió a 7 dies; els neteja, els valida i els desa al Data Lake | La primera vegada i cada dia que es vulgui una previsió actualitzada |
| `python -m cpd descargar --sin-ccaa` | Igual, sense la demanda per comunitat autònoma (més ràpid) | Actualitzacions ràpides |
| `python -m cpd descargar --sin-temperatura` | Igual, sense AEMET | Si no hi ha clau d'AEMET o AEMET no respon |
| `python -m cpd warehouse` | Carrega el Data Warehouse DuckDB amb les taules netes | Després de cada descàrrega |
| `python -m cpd entrenar consumo` | Valida i entrena els models de demanda i genera les previsions | Després de cada descàrrega |
| `python -m cpd entrenar punta` | Igual per a la potència punta diària i mensual; a més compara la predicció a 1 dia amb la previsió oficial de REE | Després de cada descàrrega |
| `python -m cpd descargar --sin-horaria` | Descàrrega sense la demanda cada 5 minuts (la més lenta la primera vegada) | Actualitzacions ràpides |
| `python -m cpd entrenar precio` | El mateix per al preu de l'electricitat | Després de cada descàrrega |
| `python -m cpd puntuar` | Puntuació de viabilitat de tots els municipis per a un CPD (opcions: `--potencia-mw`, `--pue`, `--factor-carga`, `--poblacion-minima`, `--excluir-islas`, `--comunidad`, `--provincia`, `--top`). Desa `models/viabilidad/puntuacion_municipios.csv` | Per comparar ubicacions |
| `python -m cpd descargar --sin-territorio` | Igual, sense els indicadors territorials (connectivitat, xarxa elèctrica, relleu, sismicitat, aigua, renovables i socioeconomia) | Actualitzacions ràpides o si OpenStreetMap o WRI no responen |
| `python -m cpd costes` | CAPEX i OPEX d'un CPD d'1, 10 i 100 MW (edge, empresa i hyperscale) a tots els municipis. Escriu `models/costes/costes_<preset>.csv` i `resumen.json` i comprova que el CAPEX hyperscale cau en el rang de referència | Després d'`entrenar precio` o en canviar un supòsit |
| `python -m cpd validar` | Valida amb els CPD de PeeringDB: classificador amb validació espacial, SHAP i contrast amb la puntuació. Escriu `models/validacion/metricas.json` i les figures `13_validacion_*.png` | Per comprovar si la puntuació i els indicadors expliquen on és el mercat |
| `python -m cpd descargar --sin-municipios` | Descàrrega sense els municipis ni el seu clima | Actualitzacions ràpides |
| `python -m cpd descargar --sin-transporte` | Igual, sense les distàncies a l'autovia i a l'aeroport | Si OpenStreetMap no respon |
| `python -m cpd puntuar --comunidad MD --comunidad CT` | Cerca només en aquestes comunitats (per codi). `--provincia Sevilla` fa el mateix amb províncies (nom de l'INE); si s'usen les dues opcions, el municipi ha de complir ambdues. Substitueix l'últim resultat desat | Per triar dins d'una zona |
| `python -m cpd -v <comando>` | Mostra el detall del procés (cada consulta a l'API, etc.) | Per seguir el progrés o diagnosticar |

### Exemple: descarregar les dades

```
> python -m cpd descargar
[OK] demanda_diaria: 5802 filas (2011-01-01 00:00:00 → 2026-11-19 00:00:00), huecos=0
[OK] demanda_ccaa_mensual: 2520 filas (2015-01-01 00:00:00 → 2026-08-01 00:00:00), huecos=0
[OK] precio_horario: 113016 filas (2013-12-31 23:00:00+00:00 → 2026-11-22 22:00:00+00:00), huecos=0
[OK] temperatura_diaria: 5803 días (2011-01-01 → 2026-11-20), sin dato=0, estaciones de media=17.7
[OK] prevision_temperatura: 7 días (2026-11-23 → 2026-11-29)
```

`[OK]` indica que la taula ha passat la validació (sense duplicats ni valors fora de rang). `[REVISAR]` indica que hi ha alguna cosa a mirar a `data/processed/validacion_electricidad.json`.

### Exemple: entrenar un model

```
> python -m cpd entrenar consumo
Datos: {'desde': '2011-01-01', 'hasta': '2026-11-22', 'dias': 5805}

Corto plazo (backtesting diario)
  modelo                         MAE          RMSE   MAPE %   MASE
  gradient_boosting         21,395.1      28,264.8     2.94   0.71
  gb_sin_temperatura        26,622.9      33,948.9     3.65   0.88
  gb_climatologia           24,182.4      30,504.9     3.34   0.80
  gb_temperatura_real       16,490.3      21,147.1     2.32   0.55
  ingenuo_semanal           41,251.5      56,689.9     5.69   1.37
  ingenuo_anual             35,762.4      49,543.8     4.89   1.18

Largo plazo (backtesting mensual)
  modelo                         MAE          RMSE   MAPE %   MASE
  holt_winters             610,593.9     808,992.0     2.78   0.89
  ingenuo_anual            722,125.1     947,217.1     3.32   1.05
```

(Les dates en UTC de la taula de preus corresponen a la mitjanit i a les 23:00 hora de Madrid.)

Com llegir la taula:

- **MAE**: error mitjà en les unitats de la sèrie (MWh/dia per al consum, €/MWh per al preu).
- **MAPE %**: error mitjà en percentatge (no es mostra per al preu perquè hi ha dies a 0 €/MWh).
- **MASE**: error comparat amb el model ingenu setmanal. Per sota d'1, el model millora l'ingenu.

El model bo és el que té **menor MAE i MASE** que els models ingenus.

`gradient_boosting` és el model que es desa i s'usa: amb temperatura, la previsió d'AEMET per als primers 7 dies i la temperatura normal després. Les variants `gb_*` només es calculen per comparar (sense temperatura, amb la normal des del primer dia i amb la real, que és el màxim teòric).

## 8.2 Resultats que es generen

| Fitxer | Contingut | Columnes |
|---|---|---|
| `models/consumo/prevision_diaria.csv` | Demanda dels propers 90 dies | `fecha`, `prediccion`, `inferior`, `superior` (MWh) |
| `models/consumo/prevision_mensual.csv` | Demanda dels propers 10 anys | `mes`, `prediccion`, `inferior`, `superior` (MWh) |
| `models/punta/prevision_diaria.csv` | Punta horària dels propers 90 dies | `fecha`, `prediccion`, `inferior`, `superior` (MW) |
| `models/punta/prevision_mensual.csv` | Punta màxima de cada mes dels propers 10 anys | `mes`, `prediccion`, `inferior`, `superior` (MW) |
| `models/precio/prevision_diaria.csv` | Preu dels propers 90 dies | `fecha`, `prediccion`, `inferior`, `superior` (€/MWh) |
| `models/precio/prevision_mensual.csv` | Preu mitjà mensual dels propers 10 anys | `mes`, `prediccion`, `inferior`, `superior` (€/MWh) |
| `models/precio/perfil_horario.csv` | Desviació de cada hora sobre la mitjana del dia | `mes`, `laborable`, `hora`, `desvio_eur_mwh` |
| `models/*/metricas.json` | Mètriques de validació de cada model | — |
| `models/costes/costes_<preset>.csv` | CAPEX, OPEX, cost en la vida útil i CO₂ de cada municipi, amb sufixos `_bajo` i `_alto` per al rang, i els avisos d'encaix | `codigo_ine`, `capex_*`, `opex_*`, `coste_*`, `co2_*`, `avisos` (imports en €) |
| `models/costes/resumen.json` | Estadístics per preset, extrems, desglossament i efecte de l'escenari de crisi | — |
| `models/validacion/metricas.json` | Mètriques del classificador, sensibilitat, SHAP i contrast amb la puntuació | — |

`inferior` i `superior` delimiten l'**interval del 90 %**: s'espera que 9 de cada 10 valors reals caiguin a dins.

Els CSV s'obren directament amb Excel (separador coma, punt decimal).

## 8.3 Ús des de Python: simular un CPD

```python
import pandas as pd
from cpd.models import consumo, precio

prevision_precio = pd.read_csv("models/precio/prevision_mensual.csv", parse_dates=["mes"])
prevision_demanda = pd.read_csv("models/consumo/prevision_mensual.csv", parse_dates=["mes"])

# CPD de 50 MW de potencia TI, PUE 1,3, funcionando al 75 % de media, desde enero de 2028
coste = precio.coste_energia_cpd(prevision_precio, potencia_it_mw=50, pue=1.3, factor_carga=0.75,
                                 cargos_eur_mwh=0)
impacto = consumo.anadir_cpd(prevision_demanda, potencia_it_mw=50, pue=1.3, factor_carga=0.75,
                             inicio="2028-01-01")

print(coste.groupby(coste["mes"].dt.year)[["coste_optimista_eur", "coste_eur", "coste_pesimista_eur"]].sum())
print(impacto[["mes", "consumo_cpd_mwh", "peso_cpd_pct"]].tail())
```

| Paràmetre | Significat | Valors típics |
|---|---|---|
| `potencia_it_mw` | Potència dels equips informàtics | 5-20 MW (mitjà), 50-200 MW (hiperescala) |
| `pue` | *Power Usage Effectiveness*: energia total / energia TI | 1,1-1,2 (molt eficient), 1,3-1,5 (habitual), > 1,6 (antic) |
| `factor_carga` | Ús mitjà respecte a la potència instal·lada | 0,6-0,85 |
| `cargos_eur_mwh` | Peatges, càrrecs i impostos que se sumen al preu de mercat | Depèn de la tarifa d'accés |

## 8.4 Consultes al Data Warehouse

```python
from cpd.warehouse import consultar
consultar("SELECT * FROM vw_precio_diario WHERE fecha >= '2026-01-01' ORDER BY fecha")
```

L'esquema complet és a l'[informe d'emmagatzematge](03_almacenamiento.md).

## 8.5 Dashboard

### Arrencar-lo

Amb l'entorn virtual activat i les dades descarregades (manual d'instal·lació, apartat 7.4):

```powershell
streamlit run app.py
```

S'obre al navegador a `http://localhost:8501`. Per tancar-lo, prem Ctrl+C al terminal.

### Ús pas a pas

1. **Descriu el CPD** a dalt de la barra lateral: tria una *mida de referència* (edge, empresa o hyperscale) i ajusta la potència TI (per exemple 50 MW). El PUE (pren el típic de la refrigeració triada: 1,50 amb aire, 1,08 amb immersió; es pot retocar), el factor de càrrega, el Tier i la refrigeració són al bloc plegat **Detalls tècnics del CPD**.
2. **Tria la zona** (comunitats o províncies; buit = tota Espanya). Al bloc plegat **Filtres** hi ha els habitants mínims del municipi (0 per defecte, és a dir, sense filtre) i a 50 km, i "Només sistema peninsular".
   Si el CPD té **requisits** (per exemple, un client que exigeix un 60 % d'energia renovable, menys de 2 ms fins al punt neutre o poc consum d'aigua), posa'ls al bloc plegat **Requisits del CPD**: els municipis que no els compleixen queden exclosos i la fitxa diu per què. Si cap municipi ho compleix tot alhora, el dashboard no es trenca: avisa i diu quants municipis treu cada filtre per si sol, per saber quin relaxar.
3. **Els pesos de la nota són fixos**: els del perfil «CPD gran» aprovats al Gate 2 (secció 4.9). No es poden canviar des del dashboard (decisió I22).
4. Baixa fins a **02 · Els millors municipis** i mira la taula dels 150 millors. Amb els botons descarregues en CSV aquests 150 o tots els municipis.
5. A **03 · Simulador de costos**, escriu o tria un municipi. Veuràs la seva puntuació, el consum i el cost de l'energia del primer any (amb el rang entre el preu baix i l'alt previstos; és la mateixa xifra que la partida «Energia» de la fitxa del mapa), el seu pes a la xarxa, el seu clima i la distància a l'autovia i a l'aeroport més propers. A "Compara amb" afegeix altres municipis per veure'ls l'un al costat de l'altre. Al final, el gràfic de la **demanda elèctrica nacional a 10 anys** mostra la previsió amb el seu interval i la mateixa demanda sumant-hi el CPD.
6. Per canviar l'**idioma** (Castellano, English o Català), usa el selector de dalt de tot de la barra lateral: es conserva tot el que hagis triat.

### Com interpretar els resultats

- La **nota** va d'1 a 10 en mitjos punts i surt d'una puntuació 0-100 (visible a la comparació del simulador, a les descàrregues en CSV del rànquing i en passar el ratolí per la nota de la fitxa). És relativa: compara cada municipi amb la resta de candidats, no és una probabilitat d'èxit.
- Mira el **rang de llocs** a més del lloc: «entre la 458a i la 641a posició» indica on quedaria el municipi si els pesos canviessin una mica. Dos municipis amb la mateixa nota o amb rangs que se solapen no es distingeixen de veritat.
- La **semblança al mercat** (0-100) diu quant s'assembla el municipi als que ja tenen un CPD, segons el model d'aprenentatge automàtic de la validació. No és una altra nota: mesura on és avui el mercat. Una nota alta amb una semblança baixa pot ser una oportunitat (lloc bo on encara no hi ha competència) o un avís (alguna cosa que la nota no veu, com la capacitat de la xarxa).
- El bloc **Context del municipi** dona dades que no entren a la nota però ajuden a valorar el lloc: zona inundable de 100 anys (amb avís si supera el 5 % del terme), humitat mitjana, ratxa màxima de vent, atur registrat, població de 65 anys o més i renda per persona. Passa el ratolí per cada dada per veure'n la font.
- Si tries una **zona**, la nota es recalcula només amb els seus municipis: un 85 a Andalucía i un 85 a Madrid no signifiquen el mateix.
- Les distàncies de **transport** són en línia recta des del centroide del municipi, no per carretera. Convé comprovar l'accés real de la parcel·la.
- Un municipi **exclòs** no apareix al rànquing; al simulador s'indica el motiu.
- El **cost** és només de l'energia. No inclou la inversió, el personal ni l'aigua.
- La puntuació ja té en compte la fibra, el punt neutre, la subestació, el relleu, la sismicitat i l'estrès hídric. Mentre no es descarregui AEMET, la dimensió de clima queda sense dades i el seu pes es reparteix entre les altres.
- Els **costos** són estimacions amb supòsits aproximats: serveixen per comparar municipis entre si, no com a pressupost.

### Mapa i costos

La secció **01 · Explora el mapa** és l'entrada principal. El dashboard és una sola pàgina: les seccions es recorren baixant. Amb l'interruptor **Mostra CPD reals** es pinten a sobre els CPD de PeeringDB (punts rosa); un clic en un d'ells no canvia el municipi triat.

1. A la barra lateral, tria una *mida de referència* (edge d'1 MW, empresa de 10 MW o hyperscale de 100 MW): omple la potència, el factor de càrrega, el nivell Tier i la refrigeració. Pots canviar cadascun després a **Detalls tècnics del CPD**. Al bloc **Costos** tria si el sòl es **compra** (entra al CAPEX) o es **lloga** (entra a l'OPEX), la vida útil, l'**ingrés per lloguer de potència** (€/kW/mes, preu tot inclòs per kW de TI venut; 0 = sense ingressos) per calcular el retorn de la inversió i, si vols veure l'efecte d'una crisi de preus, marca l'escenari tipus 2022.
2. Al mapa tria com acolorir (nota global d'1 a 10 o la nota 0-100 d'una dimensió, per exemple connectivitat). El mapa mostra tota Espanya alhora, amb les Canàries en un requadre a baix a l'esquerra; es pot apropar, però no allunyar més ni arrossegar-lo fora d'Espanya. El color va de vermell (menys viable) a verd (més viable), amb la llegenda a sobre del mapa; gris és un municipi exclòs pels filtres. Si distingeixes malament el vermell i el verd, activa **Mode daltònic** al costat dels controls del mapa: el mapa passa a una escala de morat a groc.
3. Fes **clic en un municipi** o cerca'l per nom. A la dreta apareix la seva fitxa: nota d'1 a 10, lloc, la semblança al mercat amb la seva lectura, el radar de dimensions i el context del municipi. **Sota el mapa**, a tota l'amplada, apareixen els seus costos: CAPEX, OPEX del primer any, cost de la vida útil i CO₂ amb el seu rang (d'optimista a pessimista), el desglossament per partides i l'OPEX any a any, i a sota el **retorn de la inversió** (ROI en la vida útil i anys per recuperar el CAPEX) i els **recursos** del CPD: energia i aigua a l'any, plantilla, parcel·la, racks i servidors.
4. Llegeix els **avisos d'encaix**: indiquen, per exemple, que la subestació de 400 kV és lluny per a un CPD gran o que hi ha risc hídric amb refrigeració evaporativa.
