# Objetivo 9 · Cuadro de mandos

## Qué es { #que-es }

El dashboard de **Emplaza** es la interfaz para el usuario final: un responsable de expansión que no tiene por qué saber de modelos. Es **una sola página** con una portada y tres secciones que se recorren bajando, y una barra lateral con la configuración del CPD.

<!-- figura: dashboard-ficha | El dashboard: mapa y ficha de Tres Cantos -->
![Mapa con la ficha de Tres Cantos](../capturas/05-ficha.jpg){ .captura }

A la izquierda, el mapa coloreado por la nota y el buscador; a la derecha, la ficha del municipio elegido con su nota, el parecido al mercado, el radar de dimensiones y el contexto.

<!-- diagrama: recorrido-usuario | Recorrido del usuario por el dashboard -->
```mermaid
flowchart LR
    A[Describe el CPD<br/>en la barra lateral] --> B[01 · Mapa:<br/>dónde está lo bueno]
    B -->|clic o búsqueda| C[Ficha y costes<br/>del municipio]
    C --> D[02 · Ranking:<br/>comparar candidatos]
    D --> E[03 · Simulador:<br/>impacto en la red]
    E -->|cambia el CPD<br/>o el escenario| A
```

El recorrido va de lo general (el mapa de España) a lo concreto (un municipio y su impacto), y vuelve al principio cada vez que el usuario prueba otro escenario.

| Sección | Para qué sirve |
|---|---|
| **01 · Explora el mapa** | Mapa de los 8.132 municipios coloreado por la nota o por una dimensión; clic o búsqueda para abrir la ficha; debajo, los costes del municipio elegido |
| **02 · Los mejores municipios** | Ranking de los 150 mejores con la nota por dimensión, validación con los CPD reales y descargas en CSV |
| **03 · Simulador de costes** | Consumo, coste de la energía, huella y peso en la red de un municipio, comparación con otros y demanda nacional a 10 años |

El recorrido completo, paso a paso y con capturas, está en el [manual del dashboard](../manual/dashboard.md). El diseño de cada gráfico se explica en el [informe de visualización](../05_visualizacion.md) y los indicadores clave, en el [informe de cuadro de mandos](../06_cuadro_mandos.md).

## Tecnologías y por qué { #tecnologias }

| Pieza | Tecnología | Por qué |
|---|---|---|
| Aplicación | **Streamlit** | Toda la interfaz en Python, sin JavaScript; se itera muy rápido, algo clave con el plazo de la defensa |
| Mapa | **pydeck** (deck.gl, WebGL) | Dibuja los 8.132 polígonos con fluidez y devuelve el municipio al hacer clic |
| Gráficos | **Plotly** | Interactivos: zoom y valores al pasar el ratón |
| Estilo | CSS propio «Aurora» (`cpd.estilo`) | Fondo oscuro con degradados violeta y cian y tarjetas translúcidas, para que parezca una web actual |
| Idiomas | Catálogo propio (`cpd.traducciones`) | Castellano, inglés y catalán, con los números en el formato de cada idioma; un test exige que todo texto tenga sus traducciones |

## Principios de diseño { #principios }

- **La incertidumbre siempre a la vista**: cada coste lleva su intervalo del 90 % y cada previsión su banda.
- **Explicar la nota**: punto fuerte, punto débil, radar de las siete dimensiones y contexto del municipio (zona inundable, humedad, viento, paro, envejecimiento, renta).
- **Accesible**: modo daltónico (paleta *viridis* en lugar de rojo-verde), buscador por nombre como alternativa al clic en el mapa y animaciones que se desactivan si el sistema pide reducir el movimiento.
- **Sin callejones sin salida**: si ningún municipio cumple los requisitos, el dashboard explica qué filtro quita más municipios en lugar de fallar.
- **Funciona tras clonar**: el repositorio incluye los datos procesados y los modelos, así que basta con `streamlit run app.py`, sin claves ni descargas.

Las versiones del dashboard que se probaron y descartaron (pestañas, otras escalas de color, una web aparte) están en los [experimentos del dashboard](../experimentos/dashboard.md).
