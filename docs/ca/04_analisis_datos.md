> 🌐 [Castellano](../04_analisis_datos.md) · [English](../en/04_analisis_datos.md) · **Català**

# 4. Informe d'anàlisi de les dades

Anàlisi exploratòria de la demanda i el preu de l'electricitat a Espanya, i desenvolupament i validació dels models predictius. Les figures i xifres es regeneren amb `python scripts/informe_analisis.py` (resum numèric a `docs/figuras/resumen_analisis.json`).

## 4.1 Qualitat de les dades

Resultat de l'informe de validació de l'ETL (`data/processed/validacion_electricidad.json`), darrera execució el 23-11-2026:

| Taula | Files | Període | Duplicats | Buits | Fora de rang | Observacions |
|---|---|---|---|---|---|---|
| Demanda diària | 5.805 | 01-01-2011 → 22-11-2026 | 0 | 0 | 0 | Sèrie completa |
| Demanda mensual per CCAA | 2.520 | 01-2015 → 08-2026 | 0 | 0 | 0 (2 anul·lats) | Melilla sense dades a l'API. Dos valors **negatius** de Cantabria (jul. i ag. 2026) són un error de la font: la neteja els anul·la |
| Preu horari | 113.016 | 01-01-2014 → 22-11-2026 | 0 | 0 | 0 | El PVPC només existeix des de l'01-06-2021 (nova tarifa 2.0TD): 64.991 hores anteriors sense PVPC |
| Temperatura diària (AEMET) | 5.803 | 01-01-2011 → 20-11-2026 | 0 | 0 | — | 18 estacions (17,7 amb dada de mitjana al dia). AEMET publica amb ~2 dies de retard; aquests dies s'omplen amb la temperatura normal |

Incidències trobades i corregides durant el desenvolupament, totes amb un test automàtic associat:

1. L'API **afegeix el dia en curs** (provisional i incomplet) encara que es demani fins ahir. Es retalla.
2. L'API retorna un error 502 permanent per a Melilla. L'ETL avisa i continua.
3. Demanda autonòmica negativa a la font. S'anul·la a la neteja i no es carrega al warehouse.
4. Des d'octubre de 2025 el preu és quartihorari. S'agrega a l'hora.
5. AEMET limita les consultes a 6 mesos i a unes quantes peticions per minut (error 429). El client talla per semestres, demana les 18 estacions en una sola consulta i espera més després d'un 429. Si falta la previsió d'una comunitat, els pesos de les altres es reescalen.

## 4.2 Demanda elèctrica

![Demanda elèctrica nacional diària](../figuras/01_demanda_diaria.png)

| Any | 2011 | 2013 | 2015 | 2017 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TWh | 270,0 | 260,6 | 262,8 | 267,9 | 264,7 | 250,1 | 256,5 | 250,5 | 246,7 | 249,0 | 256,3 |

- **Tendència**: la demanda nacional és pràcticament plana des de 2011 (≈ 711 GWh/dia de mitjana), amb una lleugera baixada fins a 2023 per eficiència energètica i autoconsum solar, que no passa per la xarxa. El 2025 marca un repunt (+2,9 % sobre 2024), coherent amb l'electrificació i els nous consums com els CPD.
- **Esdeveniments**: el confinament de 2020 va baixar la demanda anual un 5,5 %. El dia de menor demanda de tota la sèrie és el **28-04-2025 (403 GWh)**, el dia de l'apagada peninsular. El màxim és el 25-01-2011 (926 GWh), una onada de fred.

![Estacionalitat de la demanda](../figuras/02_estacionalidad_demanda.png)

- **Estacionalitat anual doble**: màxims a l'hivern (calefacció) i a l'estiu (aire condicionat) i mínims a la primavera i la tardor.
- **Estacionalitat setmanal**: el cap de setmana la demanda cau un **13,2 %** respecte als dies feiners. Per això el calendari (cap de setmana, festius, ponts) és imprescindible en el model.

## 4.3 Preu de l'electricitat

![Preu del mercat diari](../figuras/03_precio_diario.png)

| Any | 2014 | 2016 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (fins al 19-11) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| €/MWh | 42,1 | 39,7 | 57,3 | 47,7 | 34,0 | 111,9 | 167,5 | 87,1 | 63,0 | 65,3 | 88,2 |

- **Tres règims**: estable entre 35 i 60 €/MWh (2014-2020); **crisi del gas** (2021-2023), amb un màxim diari de **545 €/MWh el 08-03-2022**; i tornada a nivells de 60-90 €/MWh amb molta més volatilitat des de 2024.
- **Preus zero i negatius**: 2.820 hores amb preu ≤ 0 €/MWh, el 90 % des de 2024 (784, 797 i 950 hores el 2024, 2025 i 2026) per excés de producció renovable. Abans només hi va haver episodis aïllats (177 hores a la primavera de 2014, molt eòlica, i 112 el 2022-2023).
- El 2026 mostra una pujada forta al segon semestre (167 €/MWh de mitjana a l'octubre).

![Perfil horari del preu](../figuras/04_perfil_horario_precio.png)

El **perfil horari s'ha invertit**. El 2018 l'hora més cara era a la nit i la diferència entre hores era petita. El 2026 el preu cau fins a uns 25 €/MWh entre les 12 i les 15 h (la «corba de l'ànec» de la solar) i supera els 140 €/MWh a les 20-21 h. Per a un CPD amb consum constant, això implica que la **producció fotovoltaica pròpia** o un contracte a llarg termini (PPA) solar cobreix just les hores barates, i que el risc de cost és a les hores nocturnes.

## 4.4 Correlació entre demanda i preu

![Demanda davant del preu](../figuras/05_correlacion_demanda_precio.png)

| Període | Correlació de Pearson (demanda diària, preu diari) |
|---|---|
| 2014-2020 | 0,42 |
| 2021-2023 (crisi) | 0,19 |
| 2024-avui | 0,39 |

Hi ha una correlació positiva moderada: els dies de més demanda necessiten centrals més cares (cicles combinats de gas). Durant la crisi la relació gairebé desapareix, perquè el preu el dominava el preu del gas i no la demanda. Conclusió per al model: la demanda explica només una part del preu, i les variables més determinants (preu del gas, del CO₂, vent i sol) no són a les dades actuals. És una **millora identificada** per a versions futures.

## 4.5 Distribució territorial

![Demanda per comunitat autònoma](../figuras/06_demanda_ccaa.png)

El 2025, **Cataluña (45,3 TWh), Andalucía (41,4 TWh), la Comunidad de Madrid (29,0 TWh) i la Comunitat Valenciana (27,8 TWh)** concentren el 56 % de la demanda. Són també les zones amb més CPD a Espanya (Madrid i Barcelona, segons PeeringDB). Per a la viabilitat, la demanda autonòmica serveix per mesurar el **pes relatiu** d'un CPD nou sobre la xarxa regional: un CPD de 50 MW pesa molt més a La Rioja (1,5 TWh) que a Cataluña.

## 4.6 Demanda horària i potència punta

La xarxa elèctrica no es dimensiona per a l'energia diària sinó per a la **punta**: l'hora de màxima demanda. Per saber si hi ha «disponibilitat energètica» per a un CPD cal mirar la punta. Des de 2019 REE publica la demanda peninsular cada 5 minuts: 68.969 hores.

| Taula | Files | Període | Buits | Observacions |
|---|---|---|---|---|
| Demanda horària peninsular | 68.969 | 01-01-2019 → 22-11-2026 | 223 hores | Uns 11 dies en què la font no té lectures de 03:00 a 21:00 (comprovat demanant-los un a un). No s'inventen: la vista `vw_punta_diaria` compta les hores de cada dia i el model interpola aquests dies. L'apagada del 28-04-2025 (mínim d'uns 2.100 MW) es conserva perquè és una dada real |

![Corba diària i punta per estació](../figuras/11_punta_perfil_y_estaciones.png)

- **La forma del dia canvia amb l'estació.** A l'hivern la punta és a les **20 h** (il·luminació i calefacció en tornar a casa). A l'estiu és a les **14 h**, amb una meseta de 41-42 GW entre les 12 i les 18 h (aire condicionat). A la primavera la corba és molt més baixa.
- **La punta d'estiu ja supera la d'hivern.** Fins al 2025 el màxim anual solia ser hivernal (rècord de 44.153 MW el 2021). El 2026 l'estiu va marcar **45.772 MW el 23-07-2026 a les 14 h**, i les cinc puntes més altes de la sèrie són de juliol i setembre de 2026, totes a les 14 h.
- **Conseqüència per a un CPD**: el seu consum de refrigeració és màxim just a les hores punta d'estiu. En contrapartida, aquestes mateixes hores de migdia són les de preu més baix gràcies a la solar (secció 4.3), de manera que la fotovoltaica pròpia redueix alhora el cost i el pes sobre la punta.

## 4.7 Models predictius

### Enginyeria de variables

Aplicant les tècniques de la sessió d'*Advanced Feature Engineering*, el model de curt termini utilitza aquestes variables, totes calculades només amb informació disponible abans del dia que s'ha de predir:

| Grup | Variables | Per què |
|---|---|---|
| Calendari | Dia de la setmana, mes, dia de l'any, cap de setmana, agost, Nadal | La demanda cau un ~15-20 % el cap de setmana i a l'agost |
| Festius | Festiu nacional i **pont** (feiner entre un festiu i el cap de setmana) | Coneixement del domini: un pont es comporta quasi com un festiu |
| Estacionalitat | 3 parells sinus/cosinus de període anual (Fourier) | Descriuen de forma suau el cicle hivern-primavera-estiu |
| Retards (lags) | Valor de fa 1, 2, 7, 14 i 364 dies (preu: també 28) | El més informatiu: com va ser el passat recent i el mateix dia de l'any anterior |
| Finestres mòbils | Mitjana, desviació, mínim i màxim de 7 i 28 dies (preu: també 90) | Nivell i volatilitat recents, suavitzant el soroll |
| Diferències | Variació respecte a la setmana anterior | Captura la tendència de curt termini |
| Esdeveniments | Confinament, crisi del gas, excepció ibèrica, apagada | Períodes anòmals que el model no pot deduir sol |
| **Temperatura** (consum i punta) | Temperatura mitjana, màxima i mínima; graus-dia de fred (base 15 °C) i de calor (base 21 °C); mitjana de graus-dia dels darrers 3 dies; màxima del dia anterior | La demanda té forma d'U davant de la temperatura (vegeu 4.7). La mitjana de 3 dies recull la **inèrcia tèrmica** dels edificis en les onades de calor |

Les finestres es calculen sobre la sèrie desplaçada un dia per evitar la **fuga d'informació** (*data leakage*): un test automàtic comprova que la variable del dia *t* mai no fa servir el valor de *t*.

Per a la demanda es modela el **logaritme**, que estabilitza la variància i converteix els errors en relatius. Per al preu diari no es pot fer servir, perquè des de 2024 hi ha dies a 0 €/MWh i hores negatives.

### Models

| Horitzó | Model | Detall |
|---|---|---|
| Curt termini (dies) | `HistGradientBoostingRegressor` (scikit-learn) | 600 arbres, taxa d'aprenentatge 0,05, 31 fulles, regularització L2. **Predicció recursiva**: cada dia predit alimenta els retards del següent. |
| Llarg termini del consum (mesos, 10 anys) | Holt-Winters (statsmodels) | Nivell + tendència **esmorteïda** + estacionalitat anual sobre el logaritme. L'esmorteïment evita extrapolar en línia recta durant 10 anys. |
| Llarg termini del preu (mesos, 10 anys) | AR(1) amb constant sobre el logaritme (SARIMAX de statsmodels) | **Reversió a la mitjana**: després d'un període extrem, la previsió torna gradualment a la mitjana històrica i l'interval queda acotat. |
| Referències | Ingenu setmanal (el mateix dia de la setmana anterior), ingenu anual (el mateix dia de l'any anterior) i ingenu mensual (el mateix mes de l'any anterior) | Un model només és útil si els millora. |

### Validació

Es fa servir **validació amb origen mòbil** (*walk-forward*), que respecta l'ordre temporal:

- **Curt termini**: 12 talls consecutius. En cadascun s'entrena amb tot l'històric anterior i es prediuen recursivament els 30 dies següents, cosa que cobreix l'últim any complet.
- **Llarg termini**: 3 talls separats 6 mesos, predint 24 mesos en cadascun.

Mètriques: MAE, RMSE, MAPE (només amb valors lluny de zero), R² i **MASE**, que és el MAE dividit pel del model ingenu setmanal en tot l'històric: un valor per sota d'1 indica que el model el millora.

**Intervals de confiança.** En el curt termini, l'interval del 90 % es calibra amb els quantils 5 % i 95 % de l'error real del backtesting a cada pas de l'horitzó (dia 1, dia 2…). Així reflecteix el que el model s'equivoca de debò i s'obre amb l'horitzó. En el llarg termini, per al consum se simulen 1.000 trajectòries del model Holt-Winters; per al preu es fa servir l'interval analític del model AR(1).

### Resultats: consum

**Temperatura.** L'anàlisi d'errors del primer model va mostrar que fallava sobretot a l'estiu: un 5,6 % de MAPE al setembre davant d'un 1,9 % a l'octubre, amb els pitjors dies del 4 al 8 de setembre de 2026, una onada de calor. Per això es va afegir la temperatura d'AEMET: una estació per comunitat autònoma, ponderada per la demanda elèctrica de cada comunitat.

![Temperatura i demanda](../figuras/10_temperatura_demanda.png)

La demanda feinera té **forma d'U** davant de la temperatura mitjana ponderada: és mínima cap als **18 °C (658 GWh/dia)** i puja amb el fred (calefacció) i, més encara, amb la calor (aire condicionat): **817 GWh/dia a 28 °C, un 24 % més**.

Per predir cal la temperatura **futura**, que no es coneix. Es comparen quatre formes d'usar-la:

| Model | Temperatura els dies a predir | MAPE dies 1-7 | MAPE dies 8-30 |
|---|---|---|---|
| Sense temperatura | — | 2,51 % | 3,99 % |
| Temperatura normal | La mitjana històrica d'aquella data (climatologia) | 2,99 % | 3,44 % |
| **Previsió a 7 dies (triat)** | **La previsió d'AEMET els 7 primers dies i la normal després** | **1,82 %** | **3,28 %** |
| Temperatura real | L'observada (només com a màxim teòric; a la pràctica no es coneix) | 1,82 % | 2,47 % |

Al backtesting, la «previsió» dels 7 primers dies és la temperatura observada. És una aproximació optimista, perquè els errors de la previsió d'AEMET a 1-3 dies són d'1-2 °C. En producció es fa servir la previsió real, que l'ETL descarrega cada dia (`prevision_temperatura.parquet`). Usar la temperatura normal des del primer dia empitjora els dies 1-7: quan fa un temps anormal, la temperatura normal enganya el model més que no pas no usar-ne cap.

**Curt termini** (12 talls de 30 dies, del 28-11-2025 al 22-11-2026, 360 dies predits):

| Model | MAE (MWh/dia) | RMSE (MWh/dia) | MAPE | MASE |
|---|---|---|---|---|
| **Gradient boosting amb temperatura (previsió 7 dies)** | **21.395** | **28.265** | **2,94 %** | **0,71** |
| Gradient boosting sense temperatura | 26.623 | 33.949 | 3,65 % | 0,88 |
| Gradient boosting amb temperatura normal | 24.182 | 30.505 | 3,34 % | 0,80 |
| Gradient boosting amb temperatura real (màxim teòric) | 16.490 | 21.147 | 2,32 % | 0,55 |
| Ingenu setmanal | 41.252 | 56.690 | 5,69 % | 1,37 |
| Ingenu anual | 35.762 | 49.544 | 4,89 % | 1,18 |

Amb la temperatura, el model **redueix l'error un 19 %** respecte al mateix model sense, un 48 % respecte a l'ingenu setmanal i un 40 % respecte a l'ingenu anual. Fins al 2,32 % de la previsió perfecta queda marge, que es podria aprofitar amb previsions meteorològiques a més de 7 dies.

![Backtesting del consum](../figuras/07_backtesting_consumo.png)

**Llarg termini** (3 talls de 24 mesos):

| Model | MAE (MWh/mes) | MAPE | MASE |
|---|---|---|---|
| **Holt-Winters esmorteït** | **610.594** | **2,78 %** | **0,89** |
| Ingenu anual | 722.125 | 3,32 % | 1,05 |

![Previsió del consum a 10 anys](../figuras/08_prevision_consumo.png)

**Previsió**: la demanda nacional s'estabilitza al voltant de **265 TWh/any** (escenari central), amb un interval del 90 % que s'obre de 245-285 TWh el 2027 a 213-330 TWh el 2035. El model estadístic no incorpora canvis estructurals futurs (vehicle elèctric, bombes de calor, hidrogen, nous CPD), que empenyerien la demanda cap a la part alta de l'interval. Per això el simulador permet afegir el consum d'un CPD concret sobre aquesta base (`consumo.anadir_cpd`).

### Resultats: potència punta

Objectiu: la **punta horària** de cada dia (la més gran de les 24 mitjanes horàries, en MW), la mateixa definició que fa servir la previsió oficial de REE. Es fan servir els models genèrics amb temperatura i, a llarg termini, la punta màxima de cada mes.

**Curt termini** (12 talls de 30 dies):

| Model | MAPE dies 1-7 | MAPE dies 8-30 | MAPE total | MAE (MW) |
|---|---|---|---|---|
| **Temperatura els dies 1-7 i sense després (triat)** | **2,78 %** | **5,92 %** | **5,19 %** | **1.978** |
| Sense temperatura | 3,90 % | 5,92 % | 5,45 % | 2.078 |
| Temperatura prevista 7 dies i normal després | 2,78 % | 6,87 % | 5,91 % | 2.253 |
| Temperatura real (màxim teòric) | 2,78 % | 4,96 % | 4,45 % | 1.668 |
| Ingenu setmanal | 4,04 % | 6,26 % | 5,74 % | 2.115 |
| Ingenu anual | 8,00 % | 7,39 % | 7,53 % | 2.863 |

A diferència de l'energia diària, a la punta **usar la temperatura normal a partir del dia 8 empitjora el model**. La punta depèn tant de la calor que, en un estiu anòmal com el de 2026, suposar un temps normal la infravalora (biaix del −4,8 %; els pitjors errors són l'onada de calor de setembre). Es va provar de mantenir durant uns dies l'anomalia de temperatura de l'última setmana, però millorava poc la punta i empitjorava el consum. La solució triada és un **model per horitzó** (`ModeloPorHorizonte`): el model amb temperatura els 7 primers dies i el model sense temperatura després, que conserva als seus retards si el període està sent anòmal.

![Backtesting de la punta](../figuras/07_backtesting_punta.png)

**Comparació a 1 dia amb la previsió oficial de REE** (darrers 60 dies):

| Previsió | MAE (MW) | MAPE |
|---|---|---|
| Previsió oficial de REE | 265 | 0,78 % |
| Model propi (amb la temperatura del dia) | 700 | 2,04 % |

A 1 dia, la previsió de REE és clarament millor: fa servir informació que no és pública, com la previsió meteorològica horària o la demanda en temps real. El model propi no competeix en aquest horitzó. El seu valor és als horitzons que REE no publica (30 dies i 10 anys), que són els que importen per decidir la ubicació d'un CPD.

**Llarg termini** (3 talls de 24 mesos): Holt-Winters MAPE 5,18 % davant del 5,55 % de l'ingenu anual.

![Previsió de la punta a 10 anys](../figuras/08_prevision_punta.png)

La previsió situa la punta anual en uns **47 GW** des de 2027, amb un interval del 90 % que s'obre fins a 35-64 GW el 2035. Cal prendre-la amb cautela: amb només 7 anys d'història, el model extrapola el salt de 2026. Si aquest salt és estructural (calor més freqüent, electrificació, nous CPD), es marcarien rècords cada estiu; si va ser un any excepcional, la punta tornarà a 41-44 GW.

### Resultats: preu

**Curt termini** (12 talls de 30 dies):

| Model | MAE (€/MWh) | RMSE (€/MWh) | R² | MASE |
|---|---|---|---|---|
| **Gradient boosting** | **29,0** | **37,5** | **0,53** | 1,83 |
| Ingenu setmanal | 30,7 | 42,3 | 0,40 | 1,93 |
| Ingenu anual | 52,3 | 65,9 | -0,46 | 3,29 |

El gradient boosting millora els dos models de referència, sobretot en RMSE (-11 %), és a dir, en els errors grans. La millora és molt menor que a la demanda: el preu diari depèn del vent, del sol i del gas, que el model no coneix. El MASE és més gran que 1 perquè l'últim any ha estat molt més volàtil que la mitjana històrica amb què es calcula l'escala, i en aquest any els models de referència també fallen més.

![Backtesting del preu](../figuras/07_backtesting_precio.png)

**Llarg termini** (3 talls de 24 mesos):

| Model | MAE (€/MWh) | RMSE (€/MWh) |
|---|---|---|
| Reversió a la mitjana AR(1) (triat) | 31,6 | 40,2 |
| Holt-Winters esmorteït (descartat) | 35,7 | 44,7 |
| Ingenu anual | 29,0 | 35,5 |

Cap model estadístic prediu bé el preu a 24 mesos: els períodes de validació (2023-2026) inclouen la sortida de la crisi del gas i la pujada de 2026. Es va descartar Holt-Winters perquè, a més de ser pitjor, el seu interval a 10 anys anava de 3 a més de 7.000 €/MWh. Es tria el model de **reversió a la mitjana**, que té sentit econòmic (els preus extrems tendeixen a tornar a la seva mitjana) i dona un interval acotat. Encara que l'ingenu anual té menys error a 24 mesos, no serveix a 10 anys: repetiria indefinidament l'últim any.

![Previsió del preu a 10 anys](../figuras/08_prevision_precio.png)

| Any | 2027 | 2028 | 2029 | 2030-2036 |
|---|---|---|---|---|
| Central (€/MWh) | 82,2 | 62,3 | 59,9 | 59,5 |
| Interval 90 % | 34-198 | 24-160 | 23-154 | 23-153 |

## 4.8 Aplicació al CPD: cost energètic i pes a la punta

Escenari d'exemple: CPD de **50 MW de potència TI**, PUE 1,3 i factor de càrrega del 75 %.

- Consum: 50 × 0,75 × 1,3 × 8.760 h = **427 GWh/any**, el **0,16 %** de la demanda nacional prevista.
- Cost de l'energia (només preu de mercat, sense peatges ni càrrecs):

| Any | Optimista | Central | Pessimista |
|---|---|---|---|
| 2027 | 14,6 M€ | **35,1 M€** | 84,4 M€ |
| 2028 | 10,4 M€ | **26,7 M€** | 68,6 M€ |
| 2030 en endavant | 9,9 M€ | **25,4 M€** | 65,3 M€ |

![Cost anual de l'energia del CPD](../figuras/09_coste_cpd_ejemplo.png)

**Pes a la punta.** A l'hora punta cal suposar el CPD a plena potència: 50 MW × 1,3 = **65 MW**, un **0,14 %** de la punta prevista de 47 GW (`punta.peso_en_punta`). A nivell nacional és poc, però les xarxes de distribució i els nusos de connexió tenen capacitats de desenes o centenars de MW. Per això la disponibilitat real es decidirà per la capacitat d'accés del nus proper a cada municipi, que s'integrarà a la puntuació de viabilitat.

L'amplitud entre escenaris (de 10 a 65 M€ l'any) mostra que **el preu de l'energia és el principal risc econòmic** del CPD. Recomanacions que se'n deriven de l'anàlisi:

1. Assegurar part del subministrament amb **contractes a llarg termini (PPA)** per reduir l'exposició a l'escenari pessimista.
2. Instal·lar **fotovoltaica pròpia**: cobreix les hores de migdia, que ja són les més barates, de manera que el seu valor és en la reducció de consum de xarxa més que en l'arbitratge de preu.
3. Millorar el **PUE**: passar d'1,3 a 1,2 estalvia un 7,7 % de la factura (uns 2 M€/any en l'escenari central).

## 4.9 Puntuació de viabilitat per municipi

### Dades territorials

| Taula | Font | Contingut |
|---|---|---|
| Municipis | INE (relació 2026 i padró 2025 i 2015) + Eurostat GISCO (LAU 2024) | 8.132 municipis i 49.114.494 habitants; població, creixement a 10 anys, superfície, densitat i centroide. Tots amb coordenades dins d'Espanya; 15 sense població de 2015 perquè es van crear després |
| Clima municipal | AEMET, dades diàries 2023-2025 de totes les estacions | 831 estacions vàlides (≥ 80 % de dies) de 926. Cada municipi rep la més propera: 12 km de mitjana, 41 km com a màxim. Exemples: Córdoba té 84 dies a l'any ≥ 35 °C i 841 graus-dia; Lugo, 5 dies i 83 graus-dia |
| Transport | OpenStreetMap + OurAirports | 9.968 sortides d'autovia i 42 aeroports. Mediana dels 8.132 municipis: 9,1 km a la sortida i 55,2 km a l'aeroport; entre els candidats, 2,9 km i 32 km |
| CPD existents | PeeringDB | 69 CPD amb coordenades (21 a Madrid capital, 6 a Barcelona…), usats només per **validar** |
| Connectivitat, xarxa elèctrica, relleu, sismicitat, aigua i dades per comunitat | SETID, PeeringDB, OpenStreetMap, Copernicus, BOE, WRI Aqueduct, REE, INE i MIVAU | Variables noves de cada dimensió (taula següent i seccions 4.11 a 4.13); origen a l'[informe 2](02_origen_datos.md) |

### Mètode: anàlisi multicriteri

1. Per a cada municipi es calculen les variables segons el CPD que es vol instal·lar (per defecte, 50 MW TI, PUE 1,3 i càrrega del 75 %).
2. **Exclusions**: municipis amb menys de 5.000 habitants (sense sòl industrial, serveis ni accessos per a un CPD gran) o amb menys de 100.000 habitants a 50 km (sense personal tècnic). Són dos filtres diferents i tots dos es poden canviar al dashboard (a 0 es desactiven); el motiu d'exclusió diu quin no es compleix. Opcionalment, illes, Ceuta i Melilla. Queden **1.293 candidats**.
   **Dades absents**: una variable sense dada no exclou el municipi, sinó que puntua amb la **nota neutra de 50** (el centre de l'escala, ni premia ni penalitza), i la columna `variables_sin_dato` ho registra. Afecta 16 municipis: 15 creats fa menys de 10 anys, sense creixement de població, i Melilla, la demanda de la qual no publica REE. Abans quedaven exclosos per «dades incompletes»; ara només s'exclou si falta la població, sense la qual no es poden aplicar els filtres.
   Si es tria una **zona** (comunitats o províncies), també s'exclouen els municipis de fora.
3. Cada variable es normalitza de 0 a 100 entre els candidats (min-max retallat als percentils 2 i 98), llevat de les que tenen una **escala absoluta** `(millor, pitjor)`: les de l'aigua i el consum del CPD sobre la demanda de la seva comunitat, que tenen significat físic, es puntuen contra aquests dos extrems fixos i no contra la resta de candidats (secció 4.11). En el consum l'escala va del 0 % (nota 100) a un 25 % o més de la demanda regional (nota 0); així la nota canvia amb la potència del CPD, cosa que el min-max impedia. Amb una zona triada, l'escala es calcula només dins d'aquesta: la nota respon a «quin és el millor municipi d'aquesta zona?» i **no es pot comparar amb la d'una altra zona**.
4. Les variables s'agreguen en dimensions i les dimensions, amb els seus pesos, en la puntuació global. Les dimensions sense dades s'exclouen i es reescalen les altres.

| Dimensió | Variables (pes intern) | Pes |
|---|---|---|
| Clima | Graus-dia de refrigeració (50 %), dies ≥ 35 °C (30 %), màxima absoluta (20 %) | 20 % |
| Energia | Consum del CPD sobre la demanda de la seva comunitat, amb escala absoluta 0-25 % (24 %), sistema peninsular (16 %), distància a subestació de 220 kV (25 %) i de 400 kV (15 %), totes dues en escala logarítmica, i % renovable de la comunitat (20 %) | 10 % |
| Connectivitat | Distància al punt neutre, en escala logarítmica (50 %); cobertura d'1 Gbps (30 %); cobertura de fibra FTTH (20 %) | 20 % |
| Talent | Població a 50 km, en escala logarítmica (58 %); creixement a 10 anys (25 %); % amb estudis superiors de la comunitat (17 %) | 25 % |
| Transport | Distància a la sortida d'autovia, en escala logarítmica (52 %); a l'aeroport amb vols regulars (35 %); al port, en escala logarítmica (13 %) | 15 % |
| Sòl | Proximitat a una densitat periurbana de 1.000 hab/km² (40 %); % de terreny pla (30 %); sismicitat NCSR-02 (20 %); % de sòl industrial (10 %) | 5 % |
| Aigua | Estrès hídric actual (35 %) i a 2050 (15 %), risc de sequera (30 %), variabilitat interanual (10 %) i estacional (10 %), WRI Aqueduct; els cinc amb escala absoluta (secció 4.11) | 5 % |

Els pesos entre dimensions són els de Mario i no canvien: les variables d'Arnau entren **com a criteris dins de les seves dimensions** (`CRITERIOS` a `src/cpd/viabilidad.py`). En energia i sòl, les variables de Mario conserven la seva proporció i passen a pesar el 40 % de la dimensió. Si una taula territorial encara no s'ha generat, els seus criteris s'ignoren i la dimensió es calcula amb la resta; si una dimensió sencera no té dades, s'exclou i es reescalen les altres.

Amb totes les taules generades (clima d'AEMET inclòs) no queda cap dimensió pendent, de manera que el **pes efectiu coincideix amb el nominal**: clima 20 %, energia 10 %, connectivitat 20 %, talent 25 %, transport 15 %, sòl 5 % i aigua 5 % (`models/viabilidad/resumen.json`).

### Accessibilitat per transport

No és un model predictiu: són dues distàncies mesurades que entren a la puntuació com una dimensió més.

- **Carretera (60 %)**: l'obra, els equips pesants, els recanvis i els tècnics arriben per carretera. Es mesura la distància a la **sortida** i no a la via, perquè una autovia que creua un municipi sense sortida no li dona accés. L'escala és logarítmica: passar d'1 a 5 km importa més que passar de 40 a 44 km.
- **Aeroport (40 %)**: facilita l'arribada de personal especialitzat i clients.

Limitacions:

- Les distàncies són **en línia recta** des del **centroide** del municipi: no són quilòmetres per carretera ni temps de viatge. En municipis molt extensos, el centroide pot quedar lluny del nucli urbà i dels seus accessos.
- A les illes, Ceuta i Melilla, el punt més proper pot ser a l'altra banda del mar (Melilla, a 162 km d'una sortida).
- Només compten els enllaços etiquetats com a `motorway_junction` a OpenStreetMap; en pot faltar algun.
- No s'inclou el ferrocarril. El port més proper entra amb un 13 % de la dimensió (secció 4.11).

### Validació amb els CPD existents

Si la puntuació té sentit, els municipis on el mercat ja ha construït CPD haurien de sortir ben puntuats. Cadascun dels 69 CPD de PeeringDB s'assigna al municipi candidat més proper i es mira el seu percentil. Els CPD a més de 25 km de qualsevol candidat no compten; amb tot Espanya compten els 69:

| Versió | Percentil medià | Al 25 % superior | Al 10 % superior | Comentari |
|---|---|---|---|---|
| Primera | 24 | 0 % | — | Premiava pobles de muntanya remots: Capileira, a Sierra Nevada, sortia 2n |
| Segona, sense transport | 77,4 | 52,2 % | 5,8 % | Canvis explicats més avall |
| Amb transport (pes 0,10), sense tocar la resta de pesos | 80,3 | 55,1 % | 17,4 % | Efecte d'afegir només el transport |
| **Actual: transport al 15 % i pesos revisats** | **81,3** | **59,4 %** | **21,7 %** | Clima, energia i talent baixen 5 punts cadascun perquè els pesos sumin el 100 % |

Els canvis entre la primera versió i la segona tenen sentit per si mateixos, no només perquè millorin el resultat:

- el mínim de 5.000 habitants per municipi;
- més pes al talent, que mesura la proximitat a una àrea metropolitana (personal, clients i fibra);
- el sòl valora una densitat **periurbana** (polígons industrials) i no «com menys dens, millor»;
- menys pes a l'energia, que gairebé no distingeix entre municipis peninsulars;
- l'escala es calcula només entre candidats.

**Com llegir aquesta millora.** Els pesos actuals es van triar comparant set combinacions amb transport sobre **els mateixos 69 CPD** amb què es valida, de manera que no és una prova independent: les xifres poden ser optimistes. A més, els 69 CPD es reparteixen en només 37 municipis, i els que comparteixen municipi compten diverses vegades. No es va triar la combinació amb el percentil medià més alt (84,1), perquè deixava l'energia en només un 5 %. Els pesos es presenten com a configurables, no com a veritat.

**Dins d'una zona, la validació pot ser més feble.** En triar només la Comunidad de Madrid (31 CPD), el percentil medià baixa a 57,8 i només el 35,5 % és al 25 % superior: la puntuació distingeix pitjor entre municipis d'una mateixa àrea metropolitana. Allà poden pesar factors que la puntuació no recull, com el sòl realment disponible i la capacitat de la xarxa als nusos. A Cataluña (12 CPD) el percentil és 81,5 i a Andalucía (4 CPD), 80,3, però són molt pocs casos per treure'n conclusions.

![Mapa de viabilitat](../figuras/12_mapa_viabilidad.png)

### Resultat després de la integració (CPD de 50 MW, les set dimensions)

Amb les set dimensions, les variables noves, la nota d'aigua amb escala absoluta (secció 4.11) i l'anàlisi d'estabilitat (`python -m cpd puntuar`, `models/viabilidad/puntuacion_municipios.csv`):

| Lloc | Municipi | Província | Puntuació | Clima | Connectivitat | Aigua | Prob. top 10 |
|---|---|---|---|---|---|---|---|
| 1 | **Tres Cantos** | Madrid | 82,1 | 65,4 | 97,2 | 34,2 | 99 % |
| 2 | Abrera | Barcelona | 79,3 | 82,5 | 89,6 | 58,7 | 92 % |
| 3 | Sant Adrià de Besòs | Barcelona | 79,1 | 68,0 | 99,1 | 48,8 | 95 % |
| 4 | El Prat de Llobregat | Barcelona | 78,8 | 68,5 | 99,4 | 58,7 | 85,2 % |
| 5 | Sant Boi de Llobregat | Barcelona | 78,6 | 68,5 | 99,3 | 58,7 | 85,8 % |
| 6 | Cornellà de Llobregat | Barcelona | 78,5 | 68,5 | 99,9 | 58,7 | 85 % |
| 7 | L'Hospitalet de Llobregat | Barcelona | 78,4 | 63,3 | 100,0 | 58,7 | 84 % |
| 8 | Colmenar Viejo | Madrid | 77,9 | 65,8 | 91,6 | 34,2 | 56,4 % |
| 9 | Sant Joan Despí | Barcelona | 77,6 | 61,7 | 99,2 | 58,7 | 48,4 % |
| 9 | Viladecans | Barcelona | 77,6 | 68,5 | 97,1 | 40,2 | 46,4 % |

**Validació amb els 69 CPD de PeeringDB** (`models/viabilidad/resumen.json`): comptats per CPD, el percentil medià era **91,0** (abans 81,3), amb un **75,4 %** al 25 % superior. Des del 03-12-2026 es compta **cada municipi una vegada** (37 municipis), perquè per CPD Madrid pesava tantes vegades com CPD té: percentil medià **88,7**, **64,9 %** al 25 % superior i **48,6 %** al 10 % superior. La validació amb interval i referència de població és a la secció 4.15. La connectivitat (distància al punt neutre i fibra) és la que més apropa la puntuació als CPD reals: els municipis del Llobregat, al costat del punt neutre de Barcelona, pugen als primers llocs. **No és una validació independent**: els pesos entre dimensions es van triar amb aquests mateixos CPD i els pesos interns de les variables noves són de criteri propi; la validació independent és la de la secció 4.13.

Altres municipis: Colmenar Viejo 8è, Guadarrama 12è, Barcelona 35a, Alcobendas 46è, Madrid 90a i Sevilla 836a. L'aigua penalitza el centre peninsular (Madrid i Tres Cantos, 34,2 sobre 100), però ja no l'enfonsa a 0 i només pesa un 5 %.

#### Estabilitat del rànquing davant dels pesos

Els pesos entre dimensions són una elecció, no una veritat, de manera que es mesura quant es mou el rànquing si canvien. `src/cpd/estabilidad.py` sorteja **500 combinacions de pesos** al voltant dels oficials (distribució de Dirichlet amb concentració 40: un pes del 20 % varia uns ±6 punts en una desviació típica) i recalcula el lloc de cada candidat. Sortides: `models/viabilidad/estabilidad_ranking.csv` (percentils 5, 50 i 95 del lloc, probabilitat de top 10 i de top 50) i la clau `estabilidad_ranking` de `resumen.json`. El dashboard va mostrar aquestes dues columnes (**«Posicions si canvien els pesos»**, P5-P95, i **«Prob. top 10»**) fins que la decisió I22 va fixar els pesos; l'anàlisi continua aquí i a la línia d'ordres.

- **8 dels 10 primers** continuen al top 10 en més de la meitat de les combinacions; la probabilitat mitjana de top 10 dels 10 oficials és del 77,7 %.
- **Tres Cantos** és el més robust: top 10 en el 99 % de les combinacions (lloc entre l'1 i el 3 a P5-P95).
- El **Llobregat** és sòlid (84-95 %); Colmenar Viejo, Sant Joan Despí i Viladecans són a la vora (46-56 %).
- L'**amplitud** P5-P95 mitjana dels 50 primers és de 42 llocs: el top 50 és un grup de bons candidats, no un ordre fix. Guadarrama, 12è, pot anar del 2n al 75è (top 10 en el 33 %).

La lectura prudent és citar **grups** (nord de Madrid i Llobregat) i no un únic «millor» municipi.

### Resultat de la versió anterior a la integració (referència)

Versió de Mario, **sense connectivitat, aigua ni les variables noves**; es conserva per comparar.

| Lloc | Municipi | Província | Puntuació |
|---|---|---|---|
| 1 | **Tres Cantos** | Madrid | 87,0 |
| 2 | Guadarrama | Madrid | 85,4 |
| 3 | Abrera | Barcelona | 84,6 |
| 4 | Vacarisses | Barcelona | 84,5 |
| 5 | Colmenar Viejo | Madrid | 83,9 |
| 6 | Sant Pol de Mar | Barcelona | 83,0 |
| 7 | Viladecavalls | Barcelona | 82,9 |
| 8 | Becerril de la Sierra | Madrid | 82,3 |
| 8 | Esparreguera | Barcelona | 82,3 |
| 10 | Sant Vicenç de Montalt | Barcelona | 82,0 |

Els millors municipis són al **nord de Madrid** i a l'**entorn de Barcelona**. El transport i els nous pesos canvien l'ordre. **Tres Cantos**, un dels pols reals de CPD de Madrid, passa del lloc 10è al 1r: és a 0,2 km d'una sortida d'autovia i a 18 km de Barajas. Alguns municipis de la serra baixen: Becerril de la Sierra (a 10,3 km d'una sortida) passa de l'1r al 8è, i Cercedilla, del 3r al 47è. Les grans ciutats tenen bon transport, però continuen lluny dels primers llocs: Barcelona, 175a; Madrid capital, 242a; i Sevilla, 935a, amb una nota de clima de 0,6 sobre 100.

**Canvi després de la integració:** la **connectivitat** (punts neutres, fibra i latència amb els clients) entra ja amb un 20 % de pes i l'**aigua** amb un 5 %, sense canviar els pesos entre dimensions. Com s'esperava, millora la posició dels CPD reals: el percentil medià, comptat per CPD, passa de 81,3 a 91,0 (apartat anterior).

## 4.10 Conclusions i limitacions

| Conclusió | Evidència |
|---|---|
| La demanda és molt predictible a curt termini | MAPE del 2,94 % a 30 dies (1,82 % la primera setmana), un 48 % millor que el model ingenu |
| Amb els factors disponibles, les millors ubicacions per a un CPD gran són a la perifèria ben comunicada de Madrid i Barcelona | Puntuació multicriteri contrastada amb els CPD reals (percentil medià 88,7 per municipi; els pesos entre dimensions es van ajustar sobre aquests mateixos CPD). Amb els CPD no usats per ajustar no supera la població del municipi (secció 4.15) |
| La punta del sistema ja és d'estiu i està creixent | Rècord de 45.772 MW el 23-07-2026 a les 14 h; el 2026 la punta d'estiu supera la d'hivern |
| La punta és predictible a 1 setmana però difícil a 30 dies | MAPE de 2,78 % els dies 1-7 i de 5,92 % els dies 8-30; a 1 dia, REE és el referent (0,78 %) |
| La temperatura és el principal factor extern de la demanda | Forma d'U amb mínim a 18 °C; +24 % a 28 °C; −19 % d'error en incloure-la |
| La demanda nacional és estable; el creixement vindrà de nous consums | Sèrie plana 2011-2025 i previsió d'uns 265 TWh/any |
| El preu és poc predictible i molt volàtil | Millora petita davant de l'ingenu; crisi de 2021-2023 i pujada de 2026 |
| El perfil horari del preu ha canviat per la solar | Vall de 25 €/MWh a migdia el 2026 |
| El cost energètic d'un CPD gran és de desenes de M€ l'any amb gran incertesa | 25 M€ central (10-65 M€) per a 50 MW |

**Limitacions i millores previstes**:

- Afegir com a variables el preu del gas (MIBGAS), els drets de CO₂ i la previsió de producció eòlica i solar de REE per millorar el model de preu.
- Provar previsions meteorològiques a més de 7 dies (AEMET publica tendències) per apropar-se al 2,32 % del màxim teòric.
- Baixar al nivell municipal: la demanda per municipi no és pública en obert. Es farà servir la demanda autonòmica i la capacitat d'accés de la xarxa als nusos (REE) per al factor energètic de la puntuació de viabilitat.
- Incloure peatges, càrrecs i impostos de la tarifa d'accés d'alta tensió al cost (`cargos_eur_mwh`).

## 4.11 Indicadors territorials de la integració

Variables noves per municipi (8.132, sense nuls) que alimenten les dimensions de la puntuació i els costos. Les xifres surten de `data/processed/*.parquet`.

| Dimensió | Variable | Mediana | Mínim | Màxim | Lectura |
|---|---|---|---|---|---|
| Connectivitat | Cobertura FTTH (fracció) | 0,92 | 0 | 1 | 877 municipis amb menys de la meitat de les llars amb fibra: són rurals |
| Connectivitat | Cobertura d'1 Gbps (fracció) | 0,90 | 0 | 1 | La meitat dels municipis supera el 90 % |
| Connectivitat | Distància a l'IXP (km) | 180,4 | 0,5 | 1.929 | 683 municipis a menys de 50 km d'un punt neutre; els màxims són Canarias |
| Energia | Distància a subestació de ≥ 220 kV (km) | 16,1 | 0,04 | 226,9 | 2.445 municipis a menys de 10 km |
| Energia | Distància a subestació de ≥ 400 kV (km) | 27,0 | 0,2 | 1.483 | 5.822 municipis a menys de 40 km |
| Transport | Distància al port (km) | 141,9 | 2,0 | 377,7 | Només compta si el CPD depèn de cables o logística marítima |
| Sòl | Sòl industrial (% del terme) | 0 | 0 | 53,9 | 3.998 municipis amb una mica de sòl industrial a OpenStreetMap |
| Sòl | Pendent mitjà (%) | 7,6 | 0,07 | 53,4 | 1.817 municipis amb almenys el 80 % del terreny pla (< 5 %) |
| Sòl | Acceleració sísmica bàsica (g) | 0 | 0 | 0,25 | 2.608 municipis figuren a l'annex 1 de la NCSR-02; 5.524 valen 0 g |
| Aigua | Estrès hídric actual (`bws_score`, 0-5) | 3,7 | 0 | 5 | 3.358 municipis a la categoria més alta; se satura a 5 |
| Aigua | Estrès hídric el 2050 (0-5) | 4,6 | 0 | 5 | Puja a l'escenari *business as usual* |
| Aigua | Índex d'estrès actual, sense límit | 3,7 | 0 | 7,6 | Distingeix els municipis que l'escala 0-5 empata al màxim |
| Aigua | Índex d'estrès el 2050, sense límit | 4,6 | 0 | 7,6 | Mateix índex amb l'escenari de 2050 |
| Aigua | Risc de sequera (0-5) | 3,1 | 1,8 | 3,6 | Poca dispersió entre municipis |
| Aigua | Variabilitat interanual (0-5) | 2,3 | 1,5 | 5 | |
| Aigua | Variabilitat estacional (0-5) | 1,5 | 0,6 | 2,7 | |

Punts a tenir en compte en interpretar-los:

- **Canarias distorsiona les distàncies a la infraestructura peninsular** (punt neutre, subestació de 400 kV): els seus municipis són a més de 1.000 km. La puntuació fa servir escala logarítmica i límits per percentils perquè no aixafin la resta, però qualsevol correlació sense separar les illes és enganyosa.
- **Variables per comunitat** (renovables, salari, estudis superiors): només tenen 19 valors diferents, de manera que identifiquen la regió més que el municipi. Es fan servir a la puntuació, però convé no sobreinterpretar-les.
- **Redundàncies**: l'estrès hídric actual i el de 2050 (i, amb menys força, els altres senyals d'Aqueduct), i les cobertures FTTH i d'1 Gbps, mesuren quasi el mateix. Compten dues vegades el mateix senyal dins de la seva dimensió; per això el segon criteri té menys pes.
- **Sismicitat**: la majoria de municipis val 0 g (no figuren a l'annex), per la qual cosa la variable distingeix sobretot entre «llistat» i «no llistat».
- Les distàncies són en línia recta des del centroide del municipi.

### Nota d'aigua: de la saturació a una escala absoluta

La primera versió donava **0 a 415 dels 1.293 candidats (32 %)**, inclosos Madrid, Tres Cantos i Alcobendas. Hi havia tres causes:

1. El `bws_score` d'Aqueduct **se satura a 5** a partir d'una ràtio extraccions/recurs d'1,6: 1.783 municipis empaten al màxim.
2. La puntuació normalitza entre candidats (min-max), de manera que el pitjor rep 0 i **tots els empatats al màxim treien 0**.
3. Hi havia **un sol senyal** (l'estrès de la subconca): les alternatives agregades d'Aqueduct es correlacionen 0,96-0,99 amb ell, de manera que no aportaven informació nova.

Solució (`src/cpd/etl/agua.py` i `src/cpd/viabilidad.py`):

- **Índex d'estrès sense límit**, `estres_hidrico_indice = 1 + log2(ratio / 0,1)`, amb la mateixa escala logarítmica d'Aqueduct (1 = 10 % del recurs, 4 = 80 %, 5 = 160 %…; 0 per sota del 5 %). Es calcula per al moment actual (`bws_raw`) i per al 2050 (`bau50_ws_x_r`). A Espanya va de 0 a 7,6 (mediana 3,7).
- **Tres indicadors nous** d'Aqueduct (0-5): risc de sequera (`drr_score`), variabilitat interanual (`iav_score`) i estacional (`sev_score`).
- `Criterio` admet ara una **escala absoluta** `(millor, pitjor)`: la nota es calcula contra aquests dos extrems fixos i no contra els altres candidats. És adequada per a variables amb significat físic, on «quant estrès» importa més que «més o menys que el veí».

| Criteri d'aigua | Pes a la dimensió | Escala absoluta (millor-pitjor) |
|---|---|---|
| Estrès hídric actual (índex) | 35 % | 0-8 |
| Estrès hídric el 2050 (índex) | 15 % | 0-8 |
| Risc de sequera | 30 % | 0-5 |
| Variabilitat interanual | 10 % | 0-5 |
| Variabilitat estacional | 10 % | 0-5 |

**Resultat** (`models/viabilidad/puntuacion_municipios.csv`): la nota d'aigua dels candidats va de 19,3 a 82,5 (mediana 48,6) i **ja no hi ha cap 0**.

| Municipi | Nota d'aigua | Abans |
|---|---|---|
| Madrid | 34,2 | 0 |
| Tres Cantos | 34,2 | 0 |
| Barcelona | 48,8 | — |
| Sevilla | 38,4 | — |
| Murcia | 26,9 (extreu el 756 % del seu recurs) | — |
| Zaragoza | 63,9 | — |
| Bilbao | 66,0 | — |
| Lugo | 67,3 | — |

**Limitació.** Aqueduct mesura l'estrès de la **subconca on és el municipi**. Les grans ciutats s'abasteixen d'embassaments d'altres subconques (Canal de Isabel II per a Madrid, Ter-Llobregat per a Barcelona), de manera que l'estrès local **exagera el risc de subministrament** d'aquests casos. L'escala absoluta i el pes del 5 % de la dimensió limiten l'efecte, però no l'eliminen.

Cada ETL s'ha verificat amb tests sintètics (`tests/etl/test_<módulo>.py`).

**Correlacions** (Spearman, 7.975 municipis peninsulars, sense illes, Ceuta ni Melilla perquè les distàncies no quedin dominades pel mar). Cap parell d'indicadors de dimensions diferents supera |ρ| = 0,41, de manera que les dimensions no es dupliquen entre elles:

| Parell d'indicadors | ρ |
|---|---|
| Distància a subestació de 220 kV – distància a sortida d'autovia | 0,41 |
| Cobertura d'1 Gbps – població | 0,40 |
| Població – distància a sortida d'autovia | −0,38 |
| Graus-dia de refrigeració – població | 0,36 |
| Distància a subestació de 220 kV – població | −0,33 |
| Graus-dia de refrigeració – estrès hídric | 0,32 |

Les redundàncies fortes són **dins** de cada dimensió (cobertura FTTH i d'1 Gbps; estrès hídric actual i 2050), on es reparteix el pes. La comparació dels municipis amb CPD davant de la resta és a la secció 4.13 (SHAP i contrast).

## 4.12 Model de costos M2: CAPEX i OPEX per municipi

### Objectiu i decisió

Estimar per a cada municipi quant costaria **construir (CAPEX)** i **operar (OPEX)** un CPD, amb un rang baix, central i alt. Codi: `src/cpd/costes/`; sortides a `models/costes/`; es llança amb `python -m cpd costes`.

| Alternativa | Triada? | Motiu |
|---|---|---|
| ML supervisat per predir el cost | No | No hi ha dades públiques de costos reals de CPD amb què entrenar; amb pocs projectes anunciats, sense desglossament ni any homogeni, un model aprendria soroll |
| **Model paramètric *bottom-up*** | **Sí** | Cada partida és una fórmula explícita a partir de la potència, la refrigeració i els indicadors del municipi: és transparent i explica *per què* un municipi costa més |
| Cost fix per MW | No | Donaria el mateix preu a tots els municipis i no faria servir cap indicador territorial. Es conserva com a base del CAPEX sobre la qual actuen els factors |

No hi ha entrenament: els supòsits són constants amb nom a `src/cpd/costes/supuestos.py`, cadascuna amb la seva unitat i tipus de font. La majoria són **ordres de magnitud** de tipus de font (índexs de consultores, Uptime Institute, regulació de xarxa) i s'han de contrastar abans d'usar-los en una decisió real. L'excepció és el **cost per MW**, calibrat amb una referència externa: el *Data Centre Construction Cost Index 2025* de Turner & Townsend dona **10,0 US$/W a Madrid**, uns **8,9 M€/MW** amb ~1,12 US$/€ (abans es feien servir 8,0 M€/MW). És una font citada, no descarregada ([enllaç](https://reports.turnerandtownsend.com/data-centre-construction-cost-index-2025/data-centre-cost-trends)); es comprova a `data/FUENTES.md`.

### Dades i fórmules

Entrades: els indicadors de `cpd.territorio` (graus-dia de refrigeració, pendent, sismicitat, distàncies a subestacions, preu del sòl i de l'aigua, salari, % renovable) i la **previsió mensual del preu de Mario** (`models/precio/prevision_mensual.csv`, amb els seus escenaris central, inferior i superior). Cada any d'operació és un bloc de 12 mesos i el seu preu és la mitjana d'aquests; si la vida útil supera la previsió es manté l'últim nivell anual. La previsió de preu d'Arnau es va descartar (vegeu la secció 9.7).

| Partida de CAPEX | Fórmula |
|---|---|
| Edifici i instal·lacions | `P · coste_mw_base · f_tier · f_pendiente · f_sísmico` |
| Connexió elèctrica | Per sota de 10 MW, cost fix de distribució. Des de 10 MW: posició + `distancia a 220 kV · coste/km`; amb P ≥ 100 MW i sense subestació de 400 kV a menys de 40 km se suma una subestació de transformació |
| Sòl (si es compra) | `m² de parcela · precio del suelo urbano · factor industrial` |
| Equips TI (opcional) | Servidors i racks |
| Fotovoltaica pròpia (opcional) | `MWp · coste/MWp` |

| Partida d'OPEX anual | Fórmula |
|---|---|
| Energia | `P · uso · PUE · 8.760 · (precio del año + peajes) − energía fotovoltaica · precio` |
| Aigua | `P · uso · 8.760 · WUE · precio del agua` |
| Personal | `plantilla · salario medio de la comunidad · factor de coste de empresa` |
| Manteniment i altres | Percentatges del CAPEX d'edifici i total |
| Lloguer (si es lloga) | `m² · precio del suelo · rentabilidad · (1 + IPC)^(t−1)` |

Ajustos per municipi: el **PUE** i el **WUE** reals depenen dels graus-dia de refrigeració (la variable de clima de Mario: més calor, més PUE), amb el PUE acotat entre 1,05 i 2,0; el factor de pendent va d'1,00 a 1,20 (trams de 0, 5, 10, 15 i 25 %) i el sísmic d'1,00 a 1,08 (trams de 0, 0,04, 0,08, 0,12 i 0,16 g, els de la NCSR-02). El **rang** baix-alt ja no combina tots els extrems alhora (abans, ×0,85 i ×1,20 amb el preu inferior i superior, un cas que quasi mai no es dona): són els **percentils 5 i 95 de 200 simulacions de Monte Carlo** (apartat següent). A més es calculen el CO₂ (factor nacional corregit per la quota renovable de la comunitat), el cost total a la vida útil (amb i sense descompte) i, si s'indica un ingrés per kW i mes, el ROI i el termini de recuperació.

**Escenari de crisi**: substitueix els dos primers anys de la sèrie de preus per 167,5 €/MWh (mitjana anual de l'spot de 2022) en els tres escenaris. El CAPEX no canvia.

**Avisos d'encaix** per municipi: connexió elèctrica costosa (P ≥ 50 MW i subestació de 220 kV a més de 30 km), subestació de 400 kV llunyana (P ≥ 50 MW i a més de 40 km), risc hídric (refrigeració evaporativa o adiabàtica i estrès ≥ 4) i reforç sísmic (≥ 0,16 g).

### Incertesa: Monte Carlo

`src/cpd/costes/incertidumbre.py` repeteix el càlcul 200 vegades (llavor 42, reproduïble). En cada simulació:

- els **supòsits incerts** es multipliquen per un factor sortejat amb distribució **triangular** entre un valor baix i un d'alt, amb el valor central com a moda (taula `INCERTIDUMBRES` del mòdul);
- la **trajectòria del preu elèctric** es desplaça, amb un únic nombre aleatori per simulació, cap a les bandes del 90 % de la previsió de Mario (que són els seus percentils 5 i 95). Així un any car tendeix a venir amb altres anys cars.

| Supòsit | Factor (baix – alt) | Motiu |
|---|---|---|
| Cost per MW | ×0,80 – ×1,30 | Turner & Townsend: els mercats europeus van d'uns 8 a 13 US$/W |
| Posició, línia, subestació de transformació i connexió de distribució | ×0,70 – ×1,50 | Costos unitaris de xarxa: ±30-50 % segons el traçat |
| Factor de sòl industrial | ×0,66 – ×1,20 | Entre un terç i una mica més de la meitat de l'urbà |
| Manteniment (% del CAPEX) | ×0,75 – ×2,00 | De l'1,5 % al 4 % del CAPEX d'edifici |
| Altres: assegurances, IBI (% del CAPEX) | ×0,50 – ×1,50 | Del 0,5 % a l'1,5 % |
| Peatges i càrrecs | ×0,67 – ×1,40 | De 12 a 25 €/MWh segons tarifa i període |
| Personal (FTE per MW) | ×0,60 – ×1,50 | De 0,6 a 1,5 persones per MW segons automatització i escala |

És la mateixa idea que les bandes d'error de Mario (intervals empírics del backtesting), aplicada a un model sense sèrie històrica amb què mesurar l'error.

### Mides d'exemple

| Preset | Potència TI | Tier | Refrigeració | Ús |
|---|---|---|---|---|
| edge | 1 MW | II | aire | 60 % |
| empresa | 10 MW | III | aire | 70 % |
| hyperscale | 100 MW | III | evaporativa | 80 % |

### Resultats

Medianes dels 8.132 municipis (tots amb dades completes), amb el preu previst per Mario (`models/costes/resumen.json`). El rang baix-alt són els percentils 5 i 95 de la simulació (`_bajo` i `_alto` al JSON):

| Preset | CAPEX (P5 – P95) | OPEX de l'any 1 | PUE real (mediana) | Avisos més freqüents |
|---|---|---|---|---|
| edge (1 MW) | 9,0 M€ (8,1 – 10,7) | 1,2 M€ | 1,49 | Reforç sísmic (131 municipis) |
| empresa (10 MW) | 108,6 M€ (97,8 – 129,1) | 13,6 M€ | 1,49 | Reforç sísmic (131) |
| hyperscale (100 MW) | 963,0 M€ (850,6 – 1.148,5) | 131,4 M€ | 1,24 | Risc hídric (3.358), subestació de 400 kV llunyana (2.310), connexió costosa (1.621) |

- L'**energia** és la partida dominant de l'OPEX (97,2 M€ dels 131,4 M€ de l'hyperscale) i l'**edifici** la del CAPEX (916,7 M€ de 963,0 M€).
- El CAPEX varia per municipi sobretot per la **connexió elèctrica** (empresa: de 93 a 243 M€, amb el màxim a Haría, Lanzarote) i pel pendent i la sismicitat.
- L'**escenari de crisi** (2022) puja l'OPEX de l'any 1 al voltant d'un 50 % en les tres mides (48-50 %).
- **Calibratge del clima**: el PUE es corregeix amb els graus-dia de refrigeració de Mario. L'equivalència es va ajustar amb els 8.132 municipis: 77 °C·dia per cada °C de temperatura mitjana (r = 0,88) i 334 °C·dia a 15 °C, la temperatura de referència del PUE base.

**Anàlisi de sensibilitat** (`sensibilidad_coste_vida_util` a `models/costes/resumen.json`): cada supòsit es porta al seu extrem baix i alt, un a un, i es mesura quant oscil·la el cost total a la vida útil. Hyperscale (central: 2.516,9 M€):

| Supòsit | Oscil·lació del cost de vida útil |
|---|---|
| **Preu elèctric** | **1.756 M€** |
| Cost per MW | 670 M€ |
| Manteniment (% del CAPEX) | 346 M€ |
| Peatges i càrrecs | 174 M€ |
| Altres (% del CAPEX) | 144 M€ |
| Personal (FTE per MW) | 49 M€ |

L'ordre és el mateix a edge i empresa. **L'entrada més influent de M2 és el model de preu de Mario**: més que el cost de construir. Per això la seva previsió (i les seves bandes) importa més que afinar els supòsits de cost.

Comprovació d'ordre de magnitud: el CAPEX central d'un hyperscale de 100 MW ha de caure entre 600 i 1.200 M€, el rang que se sol citar per a projectes anunciats a Espanya. `python -m cpd costes` ho comprova i retorna un codi d'error si no es compleix. Amb els supòsits actuals, la mediana (963,0 M€) i el mínim (900 M€) són dins del rang; el màxim (1.242 M€, municipi de Frigiliana) el supera lleugerament.

### Limitacions

- La majoria de supòsits són ordres de magnitud; només el cost per MW té una referència externa (Turner & Townsend, per a Madrid). Els factors de la taula d'incertesa són un judici raonat, no estimacions estadístiques: el rang P5-P95 és tan bo com aquests factors.
- Continua sense haver-hi validació contra costos reals de CPD: no existeix una sèrie pública amb què mesurar l'error del model.
- Sense economies d'escala: el cost per MW és el mateix per a 1 MW que per a 100 MW.
- El salt de 10 MW a la connexió és discontinu: amb 9,9 MW es paga la connexió de distribució i amb 10 MW, la posició i la línia.
- Els salaris, l'aigua i els peatges es mantenen constants (només el lloguer puja amb l'IPC) i l'aigua té un únic preu nacional, de manera que l'estrès hídric es reflecteix als avisos i a la puntuació, no a l'OPEX.
- La fotovoltaica fa servir unes hores equivalents úniques per a tot Espanya i no ven excedents.
- El sòl industrial no té font oberta: es fa servir el preu del sòl urbà amb un factor de 0,5.
- El **ROI** del dashboard fa servir per defecte un ingrés tot inclòs de 220 €/kW/mes per kW de TI venut (lloguer majorista de colocation d'uns 130 €/kW/mes més l'energia repercutida, perquè l'OPEX del model inclou l'energia). És un ordre de magnitud: amb 140 €/kW/mes, el lloguer sense energia, el CPD no es recuperaria mai. L'usuari el canvia a la barra lateral.

## 4.13 Validació amb CPD reals: classificador i SHAP (M4)

Complementa la validació per percentils de 4.9 amb un model d'aprenentatge automàtic. Codi: `src/cpd/validacion/`; mètriques a `models/validacion/metricas.json` i figures `docs/figuras/13_validacion_*.png`; es llança amb `python -m cpd validar`.

**No és el model que dona la puntuació ni els costos**: és una validació externa amb dues preguntes: (1) els indicadors territorials permeten distingir els municipis que ja tenen un CPD dels que no, fins i tot en una comunitat que el model no ha vist?; (2) la nota 0-100 de la plataforma puntua més alt als municipis on ja hi ha CPD?

| Alternativa | Triada? | Motiu |
|---|---|---|
| Regressió logística | Sí | Model lineal de referència, interpretable i estable amb pocs positius |
| Random Forest | Sí | Captura no linealitats sense escalar; fulles d'almenys 5 mostres |
| Gradient boosting (HGB) | Sí | Alternativa d'arbres potenciats |
| `DummyClassifier` (prevalença) | Sí, com a terra | Fixa el nivell de «no saber res» |
| Xarxes neuronals | No | Amb tan pocs positius sobreajustarien i serien opaques |
| Cerca d'hiperparàmetres | No | Amb pocs positius triar-los per validació creuada sobreajusta; es fixen per endavant |

El model de referència es tria amb un criteri fixat per endavant: el **millor PR-AUC espacial agrupat** (amb l'etiqueta ampliada, el Random Forest). Per a SHAP es fa servir el millor model d'**arbres** (admet `TreeExplainer` exacte).

**Etiqueta**: `hay_cpd`, si el municipi conté almenys un centre de dades. La llista (`src/cpd/etl/centros_datos.py`) **uneix PeeringDB (69) amb OpenStreetMap**: els elements `telecom=data_center` i `building=data_center` (98 elements, consulta Overpass del 03-12-2026, llicència ODbL), descartant els d'OSM que són a menys de 500 m d'un de PeeringDB (22). Queden **145 centres**, dels quals 99 s'assignen a municipis espanyols (els altres 46 són fora: Portugal, França, Andorra). Es va ampliar perquè PeeringDB només recull centres de colocació i amb 34 positius les mètriques tenien molta variància. Cada instal·lació s'assigna al municipi el contorn del qual la conté i, si cau fora de tots (costa, límit simplificat), al de centroide més proper a menys de 10 km; si no, queda sense assignar.

**Variables**: els indicadors numèrics de `cpd.territorio` (distàncies, cobertures, clima, estrès hídric, sismicitat, relleu, població, renovables, estudis, salari i preu del sòl). S'exclouen, amb el seu motiu registrat al JSON, les que filtren l'etiqueta (`n_cpd_existentes`, `hay_cpd`, `dist_cpd_km`), les coordenades, les marques d'imputació, les que depenen del CPD hipotètic (`peso_cpd_red_ccaa_pct`) i les sortides de la puntuació.

**Validació**: `GroupKFold` de 5 particions agrupant per comunitat autònoma, de manera que cap comunitat no sigui alhora a entrenament i prova i no es filtrin veïns. Es repeteix 5 vegades amb llavors diferents (42 més la repetició) i es compara amb una partició aleatòria estratificada, que mesura quant infla les mètriques ignorar la geografia. Tot va dins d'un `Pipeline` (imputació per mediana, escalat només a la logística) que es reajusta a cada partició. Mètriques: ROC-AUC, **PR-AUC** (la principal; la seva referència és la prevalença i no 0,5) i recall entre els 100 municipis amb més probabilitat.

**Sensibilitat**: es repeteix la validació espacial sense `poblacion_50km` ni `dist_ixp_km` (variables que codifiquen «ser gran ciutat») per veure si el model només aprèn que els CPD són a les ciutats.

**Explicabilitat**: SHAP (`TreeExplainer`) sobre el millor model d'arbres reentrenat amb tots els municipis, sobre la probabilitat de CPD, comprovant l'additivitat.

**Contrast amb la puntuació**: la nota 0-100 es fa servir com si fos la probabilitat d'un classificador i es mesura amb les mateixes mètriques. És un contrast **optimista**, perquè els pesos per defecte es van ajustar mirant aquests mateixos CPD.

### Resultats

Execució del 03-12-2026 (`models/validacion/metricas.json`): 145 centres (PeeringDB i OpenStreetMap), 99 assignats per contorn, en **51 municipis positius de 8.132** (prevalença del 0,63 %), repartits en 14 comunitats (abans, 34 municipis en 9). Els 25 plecs espacials tenen positius (abans, 21 de 25). Mitjanes de 5 repeticions, mètriques agrupades sobre les prediccions fora de mostra:

| Model | ROC-AUC espacial | **PR-AUC espacial** | Recall al top 100 (espacial) | ROC-AUC aleatòria | PR-AUC aleatòria | Recall top 100 (aleatòria) |
|---|---|---|---|---|---|---|
| Referència (prevalença) | 0,31 | 0,005 | 0,6 % | 0,49 | 0,006 | 1,2 % |
| Regressió logística | 0,90 | 0,256 | 37 % | 0,96 | 0,352 | 52 % |
| **Random Forest (triat)** | 0,95 | **0,274** | 51 % | 0,97 | 0,326 | 56 % |
| Gradient boosting (HGB) | 0,93 | 0,260 | 49 % | 0,97 | 0,301 | 53 % |

![Validació creuada espacial davant de l'aleatòria](../figuras/13_validacion_cv.png)

- **Hi ha senyal molt per sobre de l'atzar** fins i tot predint comunitats que el model no ha vist: un PR-AUC de 0,274 és unes 44 vegades la prevalença (0,0063). Però la precisió absoluta és baixa: entre els 100 municipis més probables, el model encerta uns 26 dels 51 amb CPD (recall del 51 %); la meitat queda fora.
- **Ignorar la geografia infla les mètriques**: la partició aleatòria dona un PR-AUC de 0,35 a la logística davant de 0,26 de l'espacial.
- **Sensibilitat sense «gran ciutat»** (sense població a 50 km ni distància a l'IXP): el PR-AUC espacial gairebé no canvia (Random Forest, 0,282; logística, 0,262; HGB, 0,261). El model reconstrueix el senyal urbà amb altres variables (densitat, aeroport, sòl industrial), de manera que aprèn sobretot **on és avui el mercat**.
- **SHAP** (Random Forest): les variables que més pesen són la població de fa 10 anys (10,8 % de la importància), la població (10,5 %), el % de sòl industrial (9,0 %), la densitat (8,8 %), la distància a l'aeroport (8,5 %) i a la sortida d'autovia (8,0 %; menys distància, més CPD). Pesen sobretot les variables de mida urbana.

![SHAP del millor model d'arbres](../figuras/13_validacion_shap.png)

**Contrast amb la puntuació 0-100**:

| Mesura | Valor | Referència |
|---|---|---|
| ROC-AUC de la puntuació com a classificador | 0,87 | 0,5 |
| Recall als seus 100 primers municipis | 17,6 % | 1,2 % a l'atzar |
| Puntuació mitjana dels municipis amb CPD / sense CPD | 63,5 / 46,9 | — |
| Spearman entre puntuació i probabilitat del model | 0,39 | — |
| Municipis en comú entre tots dos top 100 | 27 | — |
| ROC-AUC només entre els 1.293 candidats | 0,70 | 0,5 |

Per dimensió (ROC-AUC), les que millor separen els municipis amb CPD són transport (0,93), sòl (0,89), talent (0,84) i connectivitat (0,80); l'energia a penes (0,65). **Clima (0,36) i aigua (0,45) van al revés o no separen**: els CPD reals són a Madrid i Barcelona, més càlides i amb més estrès hídric que el nord. No és un error: la puntuació valora el que convé a un CPD nou (refrigeració i aigua més barates), mentre que el mercat actual s'ha instal·lat a prop dels clients. És la diferència entre **idoneïtat del lloc** i **ubicació del mercat**, i convé explicar-la a la defensa.

**Lectura honesta.** Amb més CPD i més variats, el model d'aprenentatge automàtic **manté el senyal**, però la puntuació encaixa **pitjor** que amb els 69 de PeeringDB: ROC-AUC de 0,90 a 0,87 i recall del top 100 del 27 % al 18 %. Era esperable: els pesos de la puntuació es van revisar amb aquests 69 centres de colocació, mentre que els CPD corporatius i públics que afegeix OpenStreetMap es reparteixen d'una altra manera. Per això aquesta és **la validació menys circular de les dues**: l'etiqueta ja no és la mateixa amb què es van triar els pesos.

![Contrast amb la puntuació](../figuras/13_validacion_contraste.png)

**Al dashboard (decisió I17).** La probabilitat fora de mostra del Random Forest amb la partició espacial (cada municipi la rep d'un model que no ha vist la seva comunitat) es desa a `models/validacion/probabilidad_municipios.csv` i es mostra com a **semblança al mercat**: el seu percentil entre els 8.132 municipis. El 90 % dels municipis amb CPD és per sobre de 90 (mediana 98,9) i la resta, al voltant de 50. La fitxa la creua amb la nota: amb nota de 7 o més i semblança de 90 o més, «zona consolidada»; amb bona nota i semblança menor, «possible oportunitat». Entre els 1.293 candidats n'hi ha 273 del primer grup i 119 del segon (per exemple Guadarrama, nota 8,0 i semblança 73). La nota (qualificació 1-10) no entra al classificador: seria una fuga i el contrast deixaria de ser independent.

### Limitacions

- **Pocs positius** (51 municipis): totes les mètriques tenen molta variància i un sol municipi mou el recall diversos punts. No hi ha conjunt de prova a part.
- **Etiqueta incompleta i heterogènia**: PeeringDB és voluntari i OpenStreetMap l'editen col·laboradors, de manera que tots dos infrarepresenten els CPD reals (part dels «falsos positius» poden ser CPD sense registrar) i la qualitat de les coordenades varia. Tampoc no distingeixen mida: un armari i un campus compten igual.
- **Biaix urbà**: els positius es concentren en poques àrees metropolitanes; el model aprèn la geografia del mercat actual, no la idoneïtat del lloc.
- Les variables per comunitat no varien dins d'aquesta i serveixen en part per identificar-la; amb la partició per comunitat no es poden memoritzar, però tampoc no aporten informació municipal.
- **Correlació no és causalitat**: que el model associï proximitat a un aeroport amb «hi ha CPD» no demostra que l'aeroport atragui CPD.

## 4.14 Comparació amb l'estructura dels models de Mario

Els models de previsió de Mario (consum, punta i preu) són l'estàndard de rigor del projecte. Aquesta secció els compara amb els models d'Arnau (M2, M4 i la puntuació) per decidir què mereixia imitar-se.

### Fortaleses i debilitats dels models de Mario

| Fortaleses | Debilitats |
|---|---|
| Marc comú (`ConfiguracionEntrenamiento` i `entrenar_y_guardar`), igual per a consum, punta i preu | El preu a 24 mesos no millora l'ingenu anual en MAE |
| Backtesting amb origen mòbil i sempre contra models ingenus (MASE) | Només 3 talls mensuals (72 punts) per al llarg termini |
| Intervals empírics a partir dels errors del backtesting (`bandas_de_error`) | Bandes a 10 anys extrapolades d'errors a 24 mesos |
| Comparació amb una referència externa (la previsió de REE) | Pesos de la puntuació revisats amb els mateixos 69 CPD que la validen |
| Resultats versionats (`metricas.json` i previsions en CSV) | Normalització relativa (origen del fracàs de l'aigua) |
| Molt volum de dades: 5.800 dies de demanda des de 2011 i 113.000 hores de preu | Sense variables exògenes de gas ni CO₂ |

### Els models d'Arnau abans de la revisió

- **M2**: sense validació externa i amb un rang que combinava tots els extrems alhora.
- **M4**: només 34 municipis positius.
- **Puntuació**: els pesos interns de les variables es van triar a criteri, sense mesurar-ne l'efecte, i l'aigua se saturava.

### Què s'ha imitat i millorat

| Pràctica de Mario | Adaptació | Secció |
|---|---|---|
| Intervals d'error (bandes) | Intervals de probabilitat a M2 per Monte Carlo (P5-P95 de 200 simulacions) | 4.12 |
| Referència externa (REE) | Referència externa per a M2: Turner & Townsend, 10,0 US$/W a Madrid | 4.12 |
| Molt volum de dades | Més dades a M4: OpenStreetMap, de 34 a 51 positius (+50 %) | 4.13 |
| Mesurar en lloc de suposar | Anàlisi de sensibilitat: tornado a M2 i estabilitat del rànquing davant dels pesos | 4.9 i 4.12 |
| Normalització relativa com a debilitat | Escala absoluta opcional a la puntuació per a variables amb significat físic (aigua) | 4.11 |

### Què no s'ha imitat i per què

El **backtesting temporal** no s'aplica a M2, perquè no hi ha una sèrie de costos reals de CPD amb què comparar, ni a M4, que és un tall transversal (un municipi, una etiqueta) i no una sèrie. L'equivalent a M4 és la validació creuada espacial per comunitat autònoma (secció 4.13), que compleix el mateix paper: mesurar el model amb dades que no ha vist.

## 4.15 Fiabilitat de la nota municipal

Auditoria del 03-12-2026 de la puntuació 0-100 de `cpd.viabilidad`. Codi de la validació: `src/cpd/fiabilidad.py`; xifres a `models/viabilidad/resumen.json` (`validacion_por_municipio`); es llança amb `python -m cpd puntuar`.

### Validació per municipi amb referència ingènua

Entre els 1.293 candidats i comptant cada municipi una vegada, es mesura el **ROC-AUC** de la nota: la probabilitat que un municipi amb CPD puntuï més que un sense. (0,5 = atzar). L'interval del 95 % surt d'1.000 rèpliques bootstrap estratificades (llavor 42). Es compara amb una **referència ingènua**: ordenar els municipis només per la seva població.

| Conjunt de CPD | Municipis amb CPD | AUC de la nota | AUC només amb la població |
|---|---|---|---|
| **Grans operadors** de colocation i hiperescala (principal) | 15 | **0,90** [0,81-0,96] | 0,89 [0,81-0,96] |
| Tots (PeeringDB i OpenStreetMap) | 49 | 0,70 [0,63-0,78] | 0,88 [0,81-0,93] |
| Només OpenStreetMap, **no usats per ajustar** | 16 | 0,60 [0,45-0,73] | 0,78 [0,63-0,89] |

- **Conjunt principal**: els grans operadors (Equinix, Digital Realty, Data4, NTT, Microsoft, Amazon…, llista a `OPERADORES_GRANDES`) són els comparables a un CPD gran com el que avalua la plataforma. La nota els separa molt bé, però **igual que la població**.
- **Mostra no vista**: els CPD que només són a OpenStreetMap no es van usar per revisar els pesos (els municipis de PeeringDB es lleven també dels negatius). Aquí la nota **no es distingeix de l'atzar** (l'interval inclou 0,5). Molts són CPD de governs i bancs, que s'ubiquen on és l'organització i no per idoneïtat del lloc. **Aquesta mostra no s'ha d'usar per reajustar els pesos**: és l'única independent.
- Comparant municipis de mida semblant (quartils de població) la nota continua separant (AUC 0,65-0,69), i en una regressió logística aporta informació més enllà de la població (p = 0,007). La nota no és només «ciutat gran», però tampoc no prediu millor que ella on és avui el mercat.

### Robustesa interna

| Prova | Resultat |
|---|---|
| Normalització min-max p2-p98 davant de rangs percentils | Spearman 0,98; 41 dels 50 primers coincideixen |
| Variables sense dada (nota neutra 50) davant de 0 o 100 | 55 candidats afectats (quasi tots per `riesgo_sequia`), cap del top 50; canvi màxim 6,3 punts |
| Pesos sortejats (Dirichlet) amb concentració 40 / 10 / 3 | 8 / 7 / 1 dels 10 primers continuen dalt; amplitud p05-p95 del lloc al top 50: 43 / 134 / 372 llocs |
| Compensació entre dimensions | Cap municipi del top 50 té una dimensió per sota de 25 |
| Potència del CPD (5, 50 i 300 MW) | Abans, rànquing idèntic; amb l'escala absoluta del pes a la xarxa (decisió I09), fins a 2 punts de canvi i el mateix top 10 |

### Limitacions que continuen obertes

- **Resolució**: entre el lloc 10 i el 50 hi ha només 3,8 punts. Per això el dashboard mostra la **nota d'1 a 10 en mitjos punts** (`viabilidad.calificacion`: 1 + 9 · puntuació / 100, arrodonida a 0,5) i, al costat del lloc, va mostrar el seu **rang p05-p95** si canvien els pesos (decisió I11) fins que la decisió I22 va fixar els pesos. La puntuació 0-100 es conserva per als càlculs i la validació.
- **Variables per comunitat**: el 23 % del pes és a variables quasi constants dins de cada comunitat (distància a l'IXP, renovables, estudis superiors, pes a la xarxa). La comunitat explica el 61 % de la variació de la nota.
- **Escala relativa**: la nota compara candidats entre si, de manera que canvia amb els filtres. Sevilla treu 51,6 per defecte i 41,7 si s'exigeix un milió d'habitants a 50 km.
- **Variables que falten**: la capacitat d'accés a la xarxa elèctrica per nus, el principal coll d'ampolla real, i el preu del sòl municipal.
- **Clima i aigua** estan correlacionades (Spearman 0,63): en part compten dues vegades el mateix.
