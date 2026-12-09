> 🌐 [Castellano](../06_cuadro_mandos.md) · [English](../en/06_cuadro_mandos.md) · **Català**

# 6. Informe de quadre de comandament

## 6.1 Objectiu

El quadre de comandament és la interfície de decisió del projecte: permet a un responsable d'expansió, sense coneixements tècnics, introduir les característiques del CPD, comparar municipis i veure previsions i costos amb la seva incertesa.

## 6.2 Usuaris i preguntes

| Usuari | Preguntes que ha de poder respondre |
|---|---|
| Direcció / expansió | Quins municipis són els millors? Quant costarà operar? Quan es recupera la inversió? |
| Enginyeria | Hi ha potència i aigua suficients? Quin pes tindrà el CPD sobre la xarxa? |
| Sostenibilitat | Petjada de carboni? Risc hídric i ambiental? |

## 6.3 Estructura

Es llança amb `streamlit run app.py`. La lògica de càlcul és en mòduls testats (`cpd.viabilidad`, `cpd.simulador`); el dashboard (`cpd.dashboard`) només presenta.

**Barra lateral (paràmetres de la decisió)**

Allò essencial és sempre a la vista; la resta, en blocs plegats amb valors per defecte raonables (decisió I13).

A dalt de tot hi ha un **selector d'idioma** (Castellano, English, Català) que tradueix tot el dashboard, amb els nombres en el format de cada idioma (decisió I14). En triar una refrigeració o una mida de referència, el **PUE** passa al típic d'aquesta refrigeració (aire 1,50; evaporativa 1,25; adiabàtica 1,30; immersió 1,08) i després es pot ajustar a mà.

| Grup | Controls | A la vista |
|---|---|---|
| CPD a instal·lar | Mida de referència (edge, empresa o hyperscale, que omple potència, càrrega, Tier i refrigeració) i potència TI (MW) | Sí |
| Zona | Comunitats i províncies (buit = tota Espanya) | Sí |
| Detalls tècnics del CPD | PUE, factor de càrrega, nivell Tier i refrigeració (aire, evaporativa, adiabàtica o immersió) | Plegat |
| Requisits del CPD | Renovable mínima de la comunitat, latència màxima al punt neutre i WUE màxim; buit = sense requisit. Exclouen municipis amb el seu motiu | Plegat |
| Costos | Sòl comprat o llogat, vida útil (5-30 anys), ingrés per lloguer de potència (€/kW/mes, per al ROI) i escenari de crisi elèctrica | Plegat |
| Filtres | Habitants mínims del municipi i a 50 km, i només sistema peninsular | Plegat |
| Pesos de la nota | Les set dimensions (clima, energia, connectivitat, talent, transport, sòl i aigua) i un botó per restablir els pesos per defecte. Si alguna dimensió no té dades, s'indica i el seu pes es reparteix entre la resta | Plegat |

Els **peatges i càrrecs** ja no es demanen: el mapa i el simulador usen els del model de costos (18 €/MWh), de manera que donen la mateixa xifra (decisió I16). El **mode daltònic** és al costat dels controls del mapa.

Qualsevol canvi recalcula a l'instant la puntuació dels 8.132 municipis.

**Pàgina i seccions**

El dashboard és una sola pàgina amb estil «Aurora» (fons fosc amb degradats violeta i cian, targetes de vidre translúcid; `src/cpd/estilo.py` i `.streamlit/config.toml`). A dalt hi ha una **portada** amb el títol i tres xifres que compten cap amunt (candidats, millor nota i municipis amb CPD, calculades amb els filtres aplicats) i una **barra de navegació fixa** amb un enllaç a cadascuna de les tres seccions. És una eina per a l'usuari final: la qualitat dels models no es mostra (continua a `models/` i a la memòria tècnica, seccions 4.7 i 4.13) i, de les previsions d'energia, només queda la demanda nacional a 10 anys dins del simulador (decisió I16). Les seccions apareixen amb una animació en arribar-hi (Chrome i Edge; en altres navegadors es veuen sense animar) i totes les animacions es desactiven si el sistema demana reduir el moviment.

| Secció | Contingut | Dades |
|---|---|---|
| 01 · Explora el mapa | Mapa de municipis clicable (acolorit per la nota d'1 a 10 o per la nota d'una dimensió, amb l'interruptor «Mostra CPD reals» que afegeix els CPD de PeeringDB), cercador per nom i fitxa del municipi: puntuació, lloc, radar de dimensions, CAPEX i OPEX amb rang baix-central-alt, desglossament per partides, OPEX any a any, avisos d'encaix, retorn de la inversió (ROI i anys per recuperar-la), energia i aigua a l'any i dimensionament (parcel·la, racks, servidors i plantilla) i context del municipi (zona inundable, humitat, ratxa màxima, atur registrat, majors de 65 i renda; no entra a la nota) | `cpd.mapa`, `cpd.ficha_costes`, `cpd.costes`, `data/processed/mapa_municipios.geojson` |
| 02 · Els millors municipis | Indicadors (candidats, millor municipi i validació amb els CPD reals), taula del rànquing amb notes per dimensió, estabilitat davant dels pesos («Posicions si canvien els pesos», P5-P95, i «Prob. top 10», de 500 combinacions sortejades; secció 4.9) i descàrrega en CSV | `cpd.viabilidad`, PeeringDB |
| 03 · Simulador de costos | Municipi triat: puntuació i lloc, consum anual, cost de l'energia de l'any 1 (central i rang; és la partida «Energia» de la fitxa del mapa), petjada de carboni, pes en la demanda de la seva comunitat i en la punta, clima, distància a l'autovia i a l'aeroport, notes per dimensió, comparació amb altres municipis i demanda elèctrica nacional a 10 anys amb i sense el CPD | `cpd.simulador`, `cpd.ficha_costes`, `models/precio`, `models/punta`, `models/consumo` |

La connectivitat no té secció pròpia: és una dimensió de la puntuació i es veu al mapa (acolorint per aquesta dimensió), al radar de la fitxa i a la taula del rànquing.

### Indicadors clau (KPI)

| KPI | Càlcul | On |
|---|---|---|
| Puntuació i lloc | Anàlisi multicriteri (vegeu l'informe d'anàlisi, secció 4.9) | Rànquing i Simulador |
| Consum anual del CPD (GWh) | Potència TI × factor de càrrega × PUE corregit pel clima del municipi × 8.760 h | Mapa i Simulador |
| Cost energètic de l'any 1 (M€) | Partida d'energia del model de costos: consum × (preu previst + 18 €/MWh de peatges i càrrecs); rang amb els preus baix i alt de la previsió | Mapa i Simulador |
| Pes del CPD en la demanda de la seva comunitat (%) | Consum del CPD / demanda dels últims 12 mesos de la comunitat | Simulador |
| Pes del CPD en la punta (%) | Potència TI × PUE corregit / punta màxima prevista del primer any complet | Simulador |
| Pes del CPD en la demanda nacional (%) | Consum del CPD / demanda nacional prevista del primer any complet (Holt-Winters, secció 4.7) | Simulador |
| Petjada de carboni (kt CO₂/any) | La del model de costos: consum de xarxa × factor nacional (0,12 t CO₂/MWh) corregit per la quota renovable de la comunitat | Mapa i Simulador |
| Accés per transport (km) | Distància en línia recta des del centroide a la sortida d'autovia i a l'aeroport amb vols regulars més propers | Simulador |
| Validació del rànquing | Percentil mitjà dels municipis amb CPD reals i percentatge al 25 % superior; només compten els CPD a 25 km o menys d'un candidat | Rànquing |
| Semblança al mercat (0-100) | Percentil, entre els 8.132 municipis, de la probabilitat fora de mostra del Random Forest de la validació (secció 4.13); la fitxa la creua amb la nota (decisió I17) | Mapa i Rànquing |
| Error de cada model | MAE, RMSE, MAPE i MASE del backtesting | Fora del dashboard des d'I14: `models/*/metricas.json` i secció 4.7 |
| CAPEX (M€) | Suma d'edifici, connexió elèctrica, sòl i, si es demanen, equips TI i fotovoltaica (secció 4.12) | Mapa |
| OPEX anual (M€) | Energia amb el preu previst per Mario, aigua, personal, manteniment i altres; amb rang baix-alt | Mapa |
| Cost total en la vida útil i CO₂ | CAPEX més la suma de l'OPEX de cada any; CO₂ amb el factor nacional corregit per la quota renovable de la comunitat | Mapa |
| Avisos d'encaix | Connexió costosa, subestació de 400 kV llunyana, risc hídric i reforç sísmic | Mapa |
| ROI i recuperació | (Ingressos de la vida útil − cost total) / CAPEX, i anys fins que els ingressos menys l'OPEX cobreixen el CAPEX. Ingrés anual = €/kW/mes × potència TI × 12 × factor de càrrega | Mapa |
| Aigua i dimensionament | Aigua = energia de TI × WUE de la refrigeració (corregit pel clima); parcel·la, edifici, racks, servidors i plantilla segons la potència i la refrigeració (secció 4.12) | Mapa |

## 6.4 Estat

Implementat i fusionat a `desarrollo` (PR #15; transport i zona de cerca, PR #18); la secció del mapa i la de costos s'afegeixen en la integració del treball d'Arnau Higueras, i el 04-12-2026 es redissenya com a pàgina única amb estil «Aurora» (decisió I12). S'ha provat sense navegador amb `streamlit.testing.AppTest` (sense excepcions) i revisat al navegador. Si falten dades, el dashboard indica quina ordre executar (`python -m cpd descargar`).

La connectivitat i l'aigua ja són dimensions de la puntuació. El mapa carrega el GeoJSON una sola vegada i el desa a la memòria cau per combinació de colors, de manera que un clic no torna a construir els 8.000 polígons. Pendent: revisar el dashboard al navegador amb el clima descarregat, perquè avui la dimensió de clima queda sense dades.
