> 🌐 [Castellano](../05_visualizacion.md) · [English](../en/05_visualizacion.md) · **Català**

# 5. Informe de visualització de dades

## 5.1 Criteris de disseny

Les visualitzacions del projecte segueixen aquests criteris, que s'apliquen tant a les figures dels informes com al dashboard:

| Criteri | Aplicació |
|---|---|
| Un missatge per gràfic | El títol diu què es veu ("Demanda mitjana per dia de la setmana"), no només la variable. |
| Gràfic segons la pregunta | Evolució → línies; comparació entre categories → barres horitzontals ordenades; relació entre variables → dispersió; incertesa → banda ombrejada. |
| Context | Es marquen els esdeveniments que expliquen anomalies (confinament, crisi del gas) amb franges ombrejades. |
| Incertesa visible | Tota previsió es dibuixa amb el seu interval del 90 %. Mai només la línia central. |
| Soroll davant de tendència | Sèrie diària en gris fi i mitjana mòbil en color a sobre. |
| Color sobri i consistent | Blau per a la dada principal o el model, taronja per a esdeveniments o comparació, gris per a referències i models ingenus. |
| Unitats clares | GWh/dia per a la demanda diària, TWh per a l'anual, €/MWh per al preu i M€ per a costos. |

## 5.2 Catàleg de visualitzacions

| Figura | Tipus | Pregunta que respon | Informe |
|---|---|---|---|
| Demanda diària amb mitjana mòbil | Línia + banda d'esdeveniment | Creix la demanda? Què va passar el 2020? | 4.2 |
| Estacionalitat mensual i setmanal | Barres | Quan es consumeix més? | 4.2 |
| Preu diari amb mitjana mòbil | Línia + banda d'esdeveniment | Com ha evolucionat el preu? | 4.3 |
| Perfil horari del preu per any | Línies | A quines hores és més barata l'energia? | 4.3 |
| Demanda davant de preu | Dispersió per període | Estan relacionats? | 4.4 |
| Demanda per comunitat autònoma | Barres horitzontals ordenades | On es concentra el consum? | 4.5 |
| Backtesting | Línies real / model / ingenu | És fiable el model? | 4.7 |
| Previsió a 10 anys | Línia + interval | Com evolucionarà? | 4.7 |
| Corba diària i punta per estació | Línies + barres agrupades | A quina hora i en quina estació és la punta? | 4.6 |
| Temperatura i demanda | Dispersió + mitjana per grau; barres per horitzó | Quant influeix la temperatura? | 4.7 |
| Cost anual del CPD | Barres amb rang | Quant costarà l'energia? | 4.8 |

## 5.3 Eines

- **matplotlib**: figures estàtiques dels informes (`scripts/informe_analisis.py`), exportades a PNG per al document de lliurament.
- **Plotly + Streamlit**: gràfics interactius del dashboard (zoom, informació en passar el ratolí, filtres).

## 5.4 Visualitzacions del dashboard

El dashboard (`streamlit run app.py`) usa **Plotly**, que és interactiu: zoom, desplaçament i informació en passar el ratolí.

| Visualització | Tipus | Pregunta que respon | Decisió de disseny |
|---|---|---|---|
| Mapa de viabilitat (secció 01 · Explora el mapa) | Mapa coroplètic dels 8.132 municipis (pydeck) | On són els millors municipis? | Cada municipi es pinta amb l'escala de color de la secció 5.5 (vermell → verd, o *viridis* en mode daltònic) amb la seva frontera; amb l'interruptor «Mostra CPD reals», els CPD existents apareixen com a punts rosa (#f472b6) amb vora blanca per contrastar amb el mercat real; els exclosos, en gris |
| Taula del rànquing | Taula amb la nota de cada dimensió | Per què un municipi puntua alt o baix? | Els 150 millors amb la nota de 1 a 10 i les set notes de 0 a 100 en columnes estretes, per comparar dimensions d'un cop d'ull i que càpiga d'ample (decisió I25); el rang de llocs si canvien els pesos es va treure amb la decisió I22 |
| Indicadors del simulador | Targetes (KPI) | Quant consumirà i costarà el CPD? Quant pesa a la xarxa? | El valor central en gran i el rang amb el preu baix i alt a l'etiqueta, perquè la incertesa estigui sempre a la vista |
| Demanda nacional a 10 anys (simulador) | Línia amb banda del 90 % i línia puntejada rosa amb el CPD sumat | Com evolucionarà la demanda i quant pesa el CPD en aquesta? | La banda es dibuixa sempre; el pes del CPD es dona també en text perquè, en un CPD de 50 MW (0,2 % de la demanda), les dues línies gairebé es toquen (decisió I16) |
| Nota per dimensió | Barres horitzontals 0-100 | En què falla el municipi triat? | Escala fixa de 0 a 100 perquè dos municipis siguin comparables |
| Previsions d'energia | Línia amb banda ombrejada | Com evolucionaran la demanda, la punta i el preu? | La banda del 90 % es dibuixa sempre: una previsió sense interval transmet una falsa seguretat. Des de la decisió I14 no són al dashboard (és per a l'usuari final) llevat de la demanda a 10 anys, que torna dins del simulador amb la decisió I16; les figures continuen en aquesta memòria |
| Qualitat dels models | Taules de mètriques | És fiable cada model? | Cada model al costat dels seus models de referència ingenus i, per a la punta, al costat de la previsió de REE. Des de la decisió I14 no és al dashboard (és per a l'usuari final); les figures continuen en aquesta memòria |
| Connectivitat | Notes per dimensió al radar i a la fitxa del mapa | Hi ha fibra i punt neutre a prop? | La connectivitat és una dimensió més de la puntuació (20 %); es veu al mapa acolorit per aquesta nota i al radar de la fitxa (secció 5.5) |

## 5.5 Mapa de municipis i fitxa de costos

La secció «01 · Explora el mapa» incorpora tres visualitzacions del mòdul d'Arnau Higueras. El mapa usa **pydeck** (`GeoJsonLayer`) i no Plotly o Folium perquè dibuixa els 8.132 polígons amb WebGL i permet seleccionar un municipi amb un clic.

| Visualització | Tipus | Pregunta que respon | Decisió de disseny |
|---|---|---|---|
| Mapa de municipis | Mapa coroplètic (polígons amb frontera) | On és cada municipi i quina nota té? | Escala de color de menys a més viable amb llegenda; els exclosos pels filtres, en gris. S'acoloreix per la nota global o per la nota d'una dimensió. Una sola vista d'Espanya amb les Canàries en un requadre a baix a l'esquerra, zoom mínim i límits (decisió I24). El GeoJSON se simplifica (300 m) perquè carregui en pocs segons |
| Radar de dimensions | Gràfic de radar | En què és bo o dolent el municipi triat? | Set eixos amb escala fixa 0-100 per comparar municipis; una sola forma per municipi |
| Desglossament de CAPEX i OPEX | Barres per partida | On se'n va els diners? | Les partides s'ordenen per mida i l'import va en M€ |
| OPEX any a any | Línia amb banda | Com evoluciona el cost d'operar i amb quina incertesa? | La banda és el rang entre el preu elèctric inferior i superior de la previsió de Mario: la incertesa del preu és la que domina l'OPEX |

**Escala de color del mapa**:

- Per defecte, **vermell → groc → verd** (paleta RdYlGn de ColorBrewer), perquè es llegeix sense llegenda com a «menys viable → més viable».
- L'escala **s'estira entre el candidat menys viable i el més viable** (avui, de 22,8 a 80,4), i la llegenda mostra aquests dos valors: amb una escala fixa de 0 a 100, cap candidat arribaria als colors dels extrems.
- **Mode daltònic** (interruptor al costat dels controls del mapa): canvia a *viridis* (morat → groc), perceptualment uniforme i llegible amb protanopia, deuteranopia i tritanopia i en escala de grisos. El vermell-verd per defecte no ho és, per això existeix l'interruptor.
- **Fronteres**: cada municipi es perfila amb el seu propi color enfosquit; l'amplada creix amb el zoom (màxim 1,5 px) perquè, a escala d'Espanya, les 8.132 fronteres no tapin l'escala.
- Gris per a l'exclòs, com a 5.1.

El mapa no és l'única manera d'arribar a un municipi: el cercador per nom dona el mateix resultat per a qui no pugui manejar el ratolí.
