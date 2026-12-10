> 🌐 **Castellano** · [English](en/05_visualizacion.md) · [Català](ca/05_visualizacion.md)

# 5. Informe de visualización de datos

## 5.1 Criterios de diseño

Las visualizaciones del proyecto siguen estos criterios, que se aplican tanto a las figuras de los informes como al dashboard:

| Criterio | Aplicación |
|---|---|
| Un mensaje por gráfico | El título dice qué se ve ("Demanda media por día de la semana"), no solo la variable. |
| Gráfico según la pregunta | Evolución → líneas; comparación entre categorías → barras horizontales ordenadas; relación entre variables → dispersión; incertidumbre → banda sombreada. |
| Contexto | Se marcan los eventos que explican anomalías (confinamiento, crisis del gas) con franjas sombreadas. |
| Incertidumbre visible | Toda previsión se dibuja con su intervalo del 90 %. Nunca solo la línea central. |
| Ruido frente a tendencia | Serie diaria en gris fino y media móvil en color encima. |
| Color sobrio y consistente | Azul para el dato principal o el modelo, naranja para eventos o comparación, gris para referencias y modelos ingenuos. |
| Unidades claras | GWh/día para la demanda diaria, TWh para la anual, €/MWh para el precio y M€ para costes. |

## 5.2 Catálogo de visualizaciones

| Figura | Tipo | Pregunta que responde | Informe |
|---|---|---|---|
| Demanda diaria con media móvil | Línea + banda de evento | ¿Crece la demanda? ¿Qué pasó en 2020? | 4.2 |
| Estacionalidad mensual y semanal | Barras | ¿Cuándo se consume más? | 4.2 |
| Precio diario con media móvil | Línea + banda de evento | ¿Cómo ha evolucionado el precio? | 4.3 |
| Perfil horario del precio por año | Líneas | ¿A qué horas es más barata la energía? | 4.3 |
| Demanda frente a precio | Dispersión por periodo | ¿Están relacionados? | 4.4 |
| Demanda por comunidad autónoma | Barras horizontales ordenadas | ¿Dónde se concentra el consumo? | 4.5 |
| Backtesting | Líneas real / modelo / ingenuo | ¿Es fiable el modelo? | 4.7 |
| Previsión a 10 años | Línea + intervalo | ¿Cómo evolucionará? | 4.7 |
| Curva diaria y punta por estación | Líneas + barras agrupadas | ¿A qué hora y en qué estación es la punta? | 4.6 |
| Temperatura y demanda | Dispersión + media por grado; barras por horizonte | ¿Cuánto influye la temperatura? | 4.7 |
| Coste anual del CPD | Barras con rango | ¿Cuánto costará la energía? | 4.8 |

## 5.3 Herramientas

- **matplotlib**: figuras estáticas de los informes (`scripts/informe_analisis.py`), exportadas a PNG para el documento de entrega.
- **Plotly + Streamlit**: gráficos interactivos del dashboard (zoom, información al pasar el ratón, filtros).

## 5.4 Visualizaciones del dashboard

El dashboard (`streamlit run app.py`) usa **Plotly**, que es interactivo: zoom, desplazamiento e información al pasar el ratón.

| Visualización | Tipo | Pregunta que responde | Decisión de diseño |
|---|---|---|---|
| Mapa de viabilidad (sección 01 · Explora el mapa) | Mapa coroplético de los 8.132 municipios (pydeck) | ¿Dónde están los mejores municipios? | Cada municipio se pinta con la escala de color de la sección 5.5 (rojo → verde, o *viridis* en modo daltónico) con su frontera; con el interruptor «Ver CPD reales», los CPD existentes aparecen como puntos rosa (#f472b6) con borde blanco para contrastar con el mercado real; los excluidos, en gris |
| Tabla del ranking | Tabla con la nota de cada dimensión | ¿Por qué un municipio puntúa alto o bajo? | Los 150 mejores con la nota de 1 a 10 y las siete notas de 0 a 100 en columnas estrechas, para comparar dimensiones de un vistazo y que quepa a lo ancho (decisión I25); el rango de puestos si cambian los pesos se quitó con la decisión I22 |
| Indicadores del simulador | Tarjetas (KPI) | ¿Cuánto consumirá y costará el CPD? ¿Cuánto pesa en la red? | El valor central en grande y el rango con el precio bajo y alto en la etiqueta, para que la incertidumbre esté siempre a la vista |
| Demanda nacional a 10 años (simulador) | Línea con banda del 90 % y línea punteada rosa con el CPD sumado | ¿Cómo evolucionará la demanda y cuánto pesa en ella el CPD? | La banda se dibuja siempre; el peso del CPD se da también en texto porque, en un CPD de 50 MW (0,2 % de la demanda), las dos líneas casi se tocan (decisión I16) |
| Nota por dimensión | Barras horizontales 0-100 | ¿En qué falla el municipio elegido? | Escala fija de 0 a 100 para que dos municipios sean comparables |
| Previsiones de energía | Línea con banda sombreada | ¿Cómo evolucionarán la demanda, la punta y el precio? | La banda del 90 % se dibuja siempre: una previsión sin intervalo transmite una falsa seguridad. Desde la decisión I14 no están en el dashboard (es para el usuario final) salvo la demanda a 10 años, que vuelve dentro del simulador con la decisión I16; las figuras siguen en esta memoria |
| Calidad de los modelos | Tablas de métricas | ¿Es fiable cada modelo? | Cada modelo junto a sus modelos de referencia ingenuos y, para la punta, junto a la previsión de REE. Desde la decisión I14 no está en el dashboard (es para el usuario final); las figuras siguen en esta memoria |
| Conectividad | Notas por dimensión en el radar y en la ficha del mapa | ¿Hay fibra y punto neutro cerca? | La conectividad es una dimensión más de la puntuación (20 %); se ve en el mapa coloreado por esa nota y en el radar de la ficha (sección 5.5) |

## 5.5 Mapa de municipios y ficha de costes

La sección «01 · Explora el mapa» incorpora tres visualizaciones del módulo de Arnau Higueras. El mapa usa **pydeck** (`GeoJsonLayer`) y no Plotly o Folium porque dibuja los 8.132 polígonos con WebGL y permite seleccionar un municipio con un clic.

| Visualización | Tipo | Pregunta que responde | Decisión de diseño |
|---|---|---|---|
| Mapa de municipios | Mapa coroplético (polígonos con frontera) | ¿Dónde está cada municipio y qué nota tiene? | Escala de color de menos a más viable con leyenda; los excluidos por los filtros, en gris. Se colorea por la nota global o por la nota de una dimensión. Una sola vista de España con Canarias en un recuadro abajo a la izquierda, zoom mínimo y límites (decisión I24). El GeoJSON se simplifica (300 m) para que cargue en pocos segundos |
| Radar de dimensiones | Gráfico de radar | ¿En qué es bueno o malo el municipio elegido? | Siete ejes con escala fija 0-100 para comparar municipios; una sola forma por municipio |
| Desglose de CAPEX y OPEX | Barras por partida | ¿En qué se va el dinero? | Las partidas se ordenan por tamaño y el importe va en M€ |
| OPEX año a año | Línea con banda | ¿Cómo evoluciona el coste de operar y con qué incertidumbre? | La banda es el rango entre el precio eléctrico inferior y superior de la previsión de Mario: la incertidumbre del precio es la que domina el OPEX |

**Escala de color del mapa**:

- Por defecto, **rojo → amarillo → verde** (paleta RdYlGn de ColorBrewer), porque se lee sin leyenda como «menos viable → más viable».
- La escala se **estira entre el candidato menos viable y el más viable** (hoy, de 22,8 a 80,4), y la leyenda muestra esos dos valores: con una escala fija de 0 a 100, ningún candidato llegaría a los colores de los extremos.
- **Modo daltónico** (interruptor junto a los controles del mapa): cambia a *viridis* (morado → amarillo), perceptualmente uniforme y legible con protanopía, deuteranopía y tritanopía y en escala de grises. El rojo-verde por defecto no lo es, por eso existe el interruptor.
- **Fronteras**: cada municipio se perfila con su propio color oscurecido; el ancho crece con el zoom (máximo 1,5 px) para que, a escala de España, las 8.132 fronteras no tapen la escala.
- Gris para lo excluido, como en 5.1.

El mapa no es la única forma de llegar a un municipio: el buscador por nombre da el mismo resultado para quien no pueda manejar el ratón.
