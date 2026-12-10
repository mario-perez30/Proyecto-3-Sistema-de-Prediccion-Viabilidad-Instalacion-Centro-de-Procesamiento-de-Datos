# Objetivo 8 · Simulador de escenarios

## Qué es { #que-es }

El simulador no es una pantalla aparte: es **todo el dashboard**. Cada vez que el usuario cambia una característica del CPD o del escenario, la plataforma recalcula al momento la nota de los 8.132 municipios, el ranking, la ficha y los costes. Así se pueden comparar escenarios del tipo «¿y si el CPD fuera de inmersión?» o «¿y si se repite la crisis de precios de 2022?».

## Qué se puede cambiar { #entradas }

<!-- diagrama: simulador | Qué se recalcula al cambiar cada entrada -->
```mermaid
flowchart LR
    subgraph Entradas
        A[CPD: potencia,<br/>PUE, refrigeración]
        B[Requisitos<br/>y filtros]
        C[Zona]
        D[Economía: suelo,<br/>vida útil, crisis]
    end
    A --> N[Nota de los<br/>8.132 municipios]
    B --> N
    C --> N
    A --> K[CAPEX, OPEX,<br/>agua y plantilla]
    D --> K
    N --> R[Mapa, ranking<br/>y ficha]
    K --> R
    A --> S[Peso en la red y<br/>demanda a 10 años]
```

Las entradas del CPD llegan a todo; los requisitos, los filtros y la zona solo cambian qué municipios compiten y, con ellos, la nota; las opciones económicas solo cambian los costes.

| Grupo | Entradas | Qué cambia en los resultados |
|---|---|---|
| **CPD** | Tamaño de referencia (edge 1 MW, empresa 10 MW, hyperscale 100 MW), potencia TI, PUE, factor de carga, Tier, refrigeración | Consumo, peso en la red (y con él la nota de energía), CAPEX, OPEX, agua, plantilla, parcela, avisos de encaje |
| **Requisitos** | Renovable mínima de la comunidad, latencia máxima al punto neutro, WUE máximo | Qué municipios quedan como candidatos |
| **Zona** | Comunidades y provincias | La nota se recalcula **solo entre los municipios de la zona** |
| **Filtros** | Habitantes mínimos del municipio y a 50 km, solo sistema peninsular | Qué municipios quedan como candidatos |
| **Economía** | Compra o alquiler del suelo, vida útil, ingreso por kW, escenario de crisis eléctrica tipo 2022 | CAPEX, OPEX, coste de la vida útil, ROI y plazo de recuperación |

## Qué devuelve { #salidas }

- **Por municipio**: nota de 1 a 10 y puesto, desglose por dimensión, parecido al mercado, CAPEX y OPEX con su intervalo del 90 %, coste en la vida útil, CO₂, ROI y años de recuperación, energía y agua al año, plantilla, parcela, racks y servidores.
- **Sobre la red**: consumo anual, potencia máxima, peso en la demanda de la comunidad y en la punta nacional, y la demanda nacional a 10 años **con y sin el CPD**.
- **Para comparar**: el ranking de los 150 mejores, la comparación lado a lado de varios municipios y la descarga en CSV.

## Ejemplos de escenarios { #ejemplos }

| Escenario | Cambio | Efecto que se ve |
|---|---|---|
| Refrigeración | Aire (PUE 1,50) → inmersión (PUE 1,08) | El consumo y la factura eléctrica bajan cerca de un 30 %; el agua es 0 |
| Crisis eléctrica | Escenario tipo 2022 activado | El OPEX del primer año sube alrededor de un 50 % en los tres tamaños; el CAPEX no cambia |
| Requisito verde | Renovable mínima del 60 % | Quedan siete comunidades (Castilla y León, Cantabria, Aragón, Galicia, Castilla-La Mancha, Navarra y Andalucía); Madrid (46 %) y Cataluña (18 %) quedan fuera |
| Requisito imposible | Renovable mínima del 100 % | Ningún candidato: el dashboard dice cuántos municipios quita cada filtro |
| Zona | Solo Andalucía | La nota se reescala dentro de Andalucía: «el mejor municipio andaluz» |

## Cómo está hecho { #como }

**Tecnología.** Python y Streamlit. La lógica está en módulos con tests (`cpd.viabilidad`, `cpd.simulador`, `cpd.costes`, `cpd.ficha_costes`) y el dashboard solo los llama. Los cálculos pesados se guardan en caché (`st.cache_data`) por combinación de parámetros, así que volver a un escenario anterior es instantáneo.

**Por qué así.** Un simulador separado del cálculo obligaría a mantener dos versiones de las mismas fórmulas. Con una sola fuente de verdad, el coste de la energía es el mismo en la ficha del mapa y en el simulador (decisión I16).

**Una decisión importante**: los requisitos del cliente son **filtros**, no pesos. Un requisito es una condición de sí o no del cliente («el 60 % de renovables o nada»), no una preferencia que se pueda compensar con otra dimensión. Ver el [experimento](../experimentos/dashboard.md#requisitos).
