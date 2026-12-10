# Rediseño del dashboard: estilo «Aurora» en una página con secciones

Fecha: 2026-12-03 · Rama: `feature/integracion-arnau` · Autor: Arnau (con Claude)

## Intención

El dashboard (`app.py` → `cpd.dashboard`) funciona, pero tiene el aspecto por defecto de
Streamlit. Arnau quiere que parezca **una web actual, moderna y dinámica**: con una paleta con
carácter, animaciones y una estructura de página web y no de herramienta interna. Se enseñará en
la defensa del 12/12/2026 y en el vídeo (F6).

## Objetivos

- Estilo **Aurora**: fondo oscuro con degradados radiales violeta (`#3b1d6e`) y cian (`#0b4b5e`)
  sobre `#0b0b18`; acentos violeta `#a78bfa`, cian `#22d3ee` y rosa `#f472b6`; tarjetas de
  cristal translúcido (`rgba(255,255,255,.06)`, borde `rgba(255,255,255,.12)`, `backdrop-filter:
  blur`); tipografía sans moderna (Inter, con alternativa del sistema).
- Estructura de **portada con secciones** en una sola página:
  - Portada: título con degradado animado («¿Dónde poner un centro de datos?»), subtítulo y tres
    cifras clave (candidatos, mejor nota, municipios con CPD) que cuentan hacia arriba al cargar.
  - Barra de navegación fija arriba con enlaces a las secciones.
  - Secciones numeradas, en este orden: **01 Explora el mapa** (mapa + ficha del municipio, lo que
    hoy es la pestaña Mapa), **02 Los mejores municipios** (Ranking), **03 Simulador de costes**,
    **04 Energía**, **05 Calidad de los modelos**.
- Animaciones: entrada escalonada de bloques al cargar, título con degradado en movimiento, cifras
  que cuentan, aparición de cada sección al hacer scroll, transiciones suaves al pasar el ratón
  por tarjetas y botones.
- El **mapa mantiene la escala semáforo** (rojo-amarillo-verde, `mapa.RAMPA_SEMAFORO`) y el
  **modo daltónico** (`RAMPA_DALTONICO`), sobre el fondo Aurora.
- Los gráficos de plotly (radar y partidas de la ficha, OPEX, previsiones de energía, simulador)
  usan una plantilla común con la paleta Aurora y fondo transparente.
- La barra lateral (CPD, filtros, pesos, costes, modo daltónico) se queda con los mismos
  controles y el estilo de cristal.

## No objetivos

- No se cambia ningún cálculo: puntuación, costes, previsiones y validación quedan igual.
- No se sale de Streamlit (se descartó una web aparte, ver Enfoques).
- No se añaden funciones nuevas al dashboard más allá de la reorganización.

## Anti-objetivos (sería un fracaso aunque funcione)

- Que se vea peor al proyectar (contraste bajo, letra pequeña) o que el semáforo deje de leerse.
- Que el dashboard sea notablemente más lento que ahora al cambiar un control.
- Que una animación tape o retrase el contenido (las animaciones duran menos de 1 s y nunca
  ocultan datos si el navegador no las soporta).
- Que se rompan los tests existentes o la forma de arrancarlo (`streamlit run app.py`).

## Restricciones

- Streamlit ≥ 1.35 (el del proyecto). Sin dependencias nuevas de Python. Sin JavaScript que
  manipule el DOM de Streamlit desde un iframe (frágil entre versiones).
- Sin conexión a internet en la defensa: nada de fuentes ni mapas base remotos; la tipografía es
  Inter si está instalada y si no la del sistema. El mapa sigue sin mapa base (`map_style=None`).
- Plazo: unos 2 días; la defensa es el 12/12/2026 y quedan F5 (documentación) y F6 (vídeo).
- El código del dashboard es de la arquitectura de Mario (`src/cpd/`): se respeta su estructura
  de módulos y sus convenciones (español, sin números mágicos, tests con `AppTest`).

## Enfoques considerados

| Enfoque | Qué supone | Elegido |
|---|---|---|
| A. Rediseño a fondo dentro de Streamlit | Tema propio (`.streamlit/config.toml`), CSS inyectado, HTML para portada y tarjetas, plantilla de plotly. ~2 días, reutiliza todo | **Sí** (elegido por Arnau por el plazo) |
| B. Web nueva aparte (API Python + interfaz web propia) | Animaciones y transiciones reales; 5-7 días, dependencias nuevas y reemplaza el dashboard de Mario | No: riesgo alto con la defensa a 9 días |
| Mezcla de A y B | Dos interfaces que mantener | Descartado |

Dentro de A se eligió, con maquetas: estilo **Aurora** (frente a «Sala de servidores» y
«Editorial claro»), **portada con secciones** (frente a mantener pestañas) y mapa en
**semáforo** (frente a escalas Aurora y Atardecer).

## Decisiones de cómo (de Arnau)

- Streamlit, estilo Aurora, una página con portada y cinco secciones numeradas, mapa semáforo.

## Decisiones de cómo (propuestas por Claude, aceptadas al aprobar este documento)

- **Tema base** en `.streamlit/config.toml` (`base = "dark"`, colores Aurora). El resto del
  estilo va en un módulo nuevo `cpd/estilo.py` con el CSS como constante y funciones que
  devuelven HTML (portada, cabecera de sección, tarjeta de cifra) y la plantilla de plotly.
  `dashboard.py` solo las llama.
- **Aparición al hacer scroll** con CSS `animation-timeline: view()` (Chrome y Edge). En Firefox y
  Safari el contenido se ve directamente, sin animación (`@supports`). No se usa JavaScript.
- **Cifras que cuentan** con CSS (`@property` + `counter`), sin JavaScript; si no se soporta,
  se ve la cifra final.
- **Navegación fija** con enlaces a anclas (`#mapa`, `#ranking`…) en HTML propio.
- **Un solo mapa**: hoy hay dos (pestaña Mapa con clic y ficha; pestaña Ranking con los CPD
  existentes encima). En una página seguida serían redundantes y duplicarían el coste de pintar
  8.000 polígonos. Se deja el de la sección 01 con un interruptor «Mostrar CPD existentes» que
  añade los puntos; la sección 02 queda con las cifras de validación y la tabla.
- `prefers-reduced-motion`: si el sistema lo pide, se desactivan las animaciones.
- **Sección 02** conserva todo lo de la pestaña Ranking salvo su mapa: cifras de validación,
  control de cuántos municipios mostrar, tabla con nota, puntuación y rango de puestos, y
  descarga del CSV.
- **Cifras de la portada** calculadas de la tabla ya filtrada, así que cambian con los filtros.
  La mejor nota se cuenta en décimas y se muestra con coma («8,5»). Sin CPD existentes cargados,
  esa tarjeta muestra «—».
- **Clic con los CPD existentes visibles**: un clic en un punto de CPD no cambia el municipio
  elegido; solo cuentan los clics en polígonos.
- **Municipios excluidos** en un gris que siga distinguiéndose sobre el fondo oscuro.

## Qué se deja al que lo construya

- Tamaños exactos, espaciados, radios, sombras y duraciones (dentro de < 1 s por animación).
- Cómo se reparte el CSS entre `config.toml` y `estilo.py`.
- Los textos de subtítulo de cada sección (cortos, en español, sin cambiar el significado).
- Cómo comprobar las animaciones: al menos una revisión visual en el navegador y tests de que
  `estilo` genera el HTML y la plantilla esperados y de que la app arranca sin excepciones
  (`AppTest`).

## Cómo se valida

- `uv run pytest -m "not red"` y `uv run ruff check .` en verde.
- Arranque con `streamlit run app.py`, revisión visual de las cinco secciones, clic en un
  municipio, buscador, modo daltónico y cambio de un control: sin errores en consola ni en el
  servidor, y sin que cambiar un control tarde perceptiblemente más que antes.
- Bitácora: decisión I12 en `docs/09_gestion_proyecto.md`; manual de usuario
  (`docs/08_manual_usuario.md`) y `docs/06_cuadro_mandos.md` actualizados a la nueva estructura.
