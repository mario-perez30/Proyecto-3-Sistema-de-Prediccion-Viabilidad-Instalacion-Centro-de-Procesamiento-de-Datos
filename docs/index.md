---
hide:
  - navigation
---

# Emplaza { .titulo-oculto }

<div class="portada" markdown>

![Emplaza](figuras/logo_emplaza_claro.svg#only-light){ .sin-zoom }
![Emplaza](figuras/logo_emplaza_oscuro.svg#only-dark){ .sin-zoom }

<p class="eslogan">Elige con datos dónde vivirán tus datos</p>

</div>

**Emplaza** es la plataforma del Proyecto 3 del Máster de FP en Inteligencia Artificial y Big Data (Stucom): un **Sistema de Predicción de Viabilidad para la Instalación de un Centro de Procesamiento de Datos**. Para cada uno de los **8.132 municipios** de España da una **nota de viabilidad de 1 a 10** para el CPD que configure el usuario, estima cuánto costaría **construirlo (CAPEX) y operarlo (OPEX)** y prevé cómo evolucionarán la demanda y el precio de la electricidad en los próximos 10 años.

<!-- figura: portada-dashboard | Portada del dashboard de Emplaza -->
![Portada del dashboard de Emplaza](capturas/01-portada.jpg){ .captura }

## Cómo leer esta documentación

La web sigue el orden de un proyecto de datos: qué se quería conseguir, cómo se hizo, qué se probó y qué se concluye.

<div class="grid cards" markdown>

-   :material-lightbulb-on-outline: **[Planteamiento](planteamiento/index.md)**

    ---

    El problema, el objetivo y las hipótesis de partida, y dónde se responde cada pregunta del enunciado.

-   :material-cogs: **[Objetivos y tecnologías](objetivos/index.md)**

    ---

    Cómo se ha resuelto cada uno de los diez objetivos del enunciado, con qué tecnologías y por qué.

-   :material-flask-outline: **[Experimentos](experimentos/index.md)**

    ---

    Qué se probó, qué resultados dio, qué funcionó y qué no, y qué se quedó o se descartó.

-   :material-flag-checkered: **[Conclusiones](conclusiones.md)**

    ---

    Qué hipótesis se cumplen, qué responde la plataforma y cuáles son sus límites.

-   :material-book-open-variant: **[Manual de uso](manual/index.md)**

    ---

    Todo para ponerla en marcha: instalar, descargar los datos, entrenar los modelos y usar el dashboard.

-   :material-play-circle-outline: **[Vídeo](video.md)**

    ---

    La plataforma funcionando con varios casos de prueba.

</div>

Los **informes de entrega** que pide el enunciado (origen de datos, almacenamiento, análisis, visualización y cuadro de mandos) están en la pestaña [Informes](informes/index.md), con la bitácora de todas las decisiones del proyecto. Todos los diagramas y gráficos de la web están numerados y reunidos en el [índice de figuras](informes/figuras.md).

!!! tip "Palabras resaltadas"
    Los términos importantes aparecen **resaltados** la primera vez que salen en cada página, como en Wikipedia. Pasa el ratón por encima para ver su definición y haz clic para ir a la página que lo explica. Todos están en el [glosario](glosario.md).

## Emplaza en cifras

| | |
|---|---|
| Municipios analizados | 8.132, con su contorno, su población y unos 50 indicadores cada uno |
| Fuentes públicas integradas | 16 (REE, AEMET, INE, Eurostat, SETID, PeeringDB, OpenStreetMap, Copernicus, BOE, WRI Aqueduct, MITECO…) |
| Dimensiones de la nota | 7: clima, energía, conectividad, talento, transporte, suelo y agua |
| Modelos | Previsión de consumo, punta y precio eléctrico; modelo de costes; clasificador de validación |
| Histórico eléctrico | Demanda diaria desde 2011 y precio horario desde 2014 (más de 113.000 horas) |
| Calidad | Tests automáticos con pytest y estilo con ruff en cada cambio (GitHub Actions) |

## Equipo

| Miembro | Responsabilidad |
|---|---|
| Mario Pérez | Datos eléctricos, previsión del consumo, la punta y el precio, puntuación de viabilidad, simulador y repositorio |
| Arnau Higueras | Datos territoriales (conectividad, red eléctrica, relieve, sismicidad, agua), modelo de costes, validación con CPD reales, mapa y dashboard |

El código está en el [repositorio del proyecto](https://github.com/mario-perez30/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos).
