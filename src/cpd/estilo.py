"""Estilo «Aurora» del dashboard: paleta, CSS global y piezas de HTML (sin lógica de datos).

Todo el aspecto visual vive aquí para que :mod:`cpd.dashboard` solo tenga que llamar a estas
funciones. Las animaciones son solo CSS (sin JavaScript): si el navegador no soporta alguna,
el contenido se ve igual, sin animar. Con ``prefers-reduced-motion`` se desactivan todas.
"""

from __future__ import annotations

import base64
import html
from dataclasses import dataclass
from pathlib import Path

import plotly.graph_objects as go

from cpd.idioma import t

FONDO = "#0b0b18"
FONDO_SECUNDARIO = "#14142a"
DEGRADADO_VIOLETA = "#3b1d6e"
DEGRADADO_CIAN = "#0b4b5e"
VIOLETA = "#a78bfa"
CIAN = "#22d3ee"
ROSA = "#f472b6"
TEXTO = "#ecebff"
BANDA = "rgba(167, 139, 250, 0.18)"
CRISTAL = "rgba(255, 255, 255, 0.06)"
BORDE_CRISTAL = "rgba(255, 255, 255, 0.12)"
TRANSPARENTE = "rgba(0, 0, 0, 0)"
REJILLA = "rgba(255, 255, 255, 0.12)"
TIPOGRAFIA = '"Inter", "Segoe UI", system-ui, sans-serif'
#: Ninguna animación que retrase contenido dura esto o más (el bucle decorativo del título va
#: aparte, en ``--ciclo-titulo``).
DURACION_MAX_S = 1.0

_CSS = f"""
:root {{ --ciclo-titulo: 6000ms; }}
html, body, .stApp, [data-testid="stSidebar"] {{ font-family: {TIPOGRAFIA}; }}
.stApp {{
  background:
    radial-gradient(circle at 15% 0%, {DEGRADADO_VIOLETA} 0%, transparent 55%),
    radial-gradient(circle at 100% 100%, {DEGRADADO_CIAN} 0%, transparent 55%),
    {FONDO};
  background-attachment: fixed;
  color: {TEXTO};
}}
/* Cabecera translúcida con desenfoque: transparente del todo, el texto de la página pasaba por
   debajo del menú al desplazarse y se mezclaban. */
[data-testid="stHeader"] {{
  background: rgba(11, 11, 24, .72);
  backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
}}
[data-testid="stSidebar"] {{
  background: rgba(11, 11, 24, 0.72);
  backdrop-filter: blur(14px);
  border-right: 1px solid {BORDE_CRISTAL};
}}
[data-testid="stSidebar"] h2 {{ color: {VIOLETA}; letter-spacing: .04em; }}

/* Tarjetas de cristal. Las secciones no llevan backdrop-filter ni transform: encerrarían la
   pantalla completa de tablas, gráficos y mapa dentro de la tarjeta. */
[data-testid="stMetric"], [class*="st-key-seccion_"] {{
  background: {CRISTAL};
  border: 1px solid {BORDE_CRISTAL};
  border-radius: 16px;
}}
[data-testid="stMetric"] {{
  backdrop-filter: blur(10px);
  transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease;
}}
[data-testid="stMetric"] {{ padding: .7rem .8rem; }}
[data-testid="stMetricValue"] {{ font-size: 1.75rem; }}
[data-testid="stMetric"]:hover {{
  transform: translateY(-2px);
  border-color: rgba(167, 139, 250, .45);
  box-shadow: 0 12px 30px -14px rgba(167, 139, 250, .55);
}}
[class*="st-key-seccion_"] {{ padding: 1.4rem 1.25rem; margin: 1.6rem 0; }}
/* Márgenes laterales más estrechos que los de Streamlit (80 px): con 1280 px de pantalla y la
   barra lateral abierta, la tabla del ranking cabía con 90 px de menos. */
[data-testid="stMainBlockContainer"] {{ padding-left: 2.5rem; padding-right: 2.5rem; }}
/* Los valores de las métricas se ajustan al ancho de su casilla (con 1280 px, «11,2 años» o
   «125.000 m²» se cortaban con «…»). */
[data-testid="stMetricValue"] {{ font-size: clamp(1.3rem, 1.75vw, 1.75rem); }}
[data-testid="stMetricValue"] > div {{ overflow: visible !important; text-overflow: clip !important; }}
/* Las etiquetas largas de las métricas pasan a otra línea en lugar de cortarse con «…». */
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {{
  white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
}}
[data-testid="stMetricValue"] {{
  background: linear-gradient(135deg, {VIOLETA}, {CIAN});
  -webkit-background-clip: text; background-clip: text; color: transparent;
  padding-bottom: .1em;  /* sin él, el degradado corta los trazos que bajan de la línea */
}}
.stButton button, .stDownloadButton button {{
  border-radius: 999px;
  border: 1px solid rgba(167, 139, 250, .45);
  transition: background .25s ease, box-shadow .25s ease;
}}
.stButton button:hover, .stDownloadButton button:hover {{
  background: linear-gradient(90deg, rgba(124, 58, 237, .35), rgba(8, 145, 178, .35));
  box-shadow: 0 0 18px -4px rgba(34, 211, 238, .6);
}}

/* Animaciones de entrada */
@keyframes subir {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes deriva {{ from {{ background-position: 0% 50%; }} to {{ background-position: 100% 50%; }} }}
.titulo-aurora {{
  background: linear-gradient(90deg, {VIOLETA}, {CIAN}, {ROSA}, {VIOLETA});
  background-size: 300% 100%;
  -webkit-background-clip: text; background-clip: text; color: transparent;
  animation: deriva var(--ciclo-titulo) linear infinite alternate;
}}
.portada > * {{ animation: subir .7s ease both; }}
.portada > *:nth-child(2) {{ animation-delay: .1s; }}
.portada > *:nth-child(3) {{ animation-delay: .2s; }}
.portada > *:nth-child(4) {{ animation-delay: .3s; }}

/* Aparición de la cabecera de cada sección al llegar a ella (Chrome y Edge; el resto la ve sin
   animar). Se anima la cabecera y no la tarjeta: una animación en la tarjeta crea un contexto
   de apilamiento que deja la pantalla completa de tablas y gráficos debajo de la página. */
@supports (animation-timeline: view()) {{
  .cabecera-seccion {{
    animation: subir linear both;
    animation-timeline: view();
    animation-range: entry 0% cover 25%;
  }}
}}

/* Portada y cabeceras de sección */
.portada {{ text-align: center; padding: 2.6rem 1rem 1.2rem; }}
.portada .logo {{ height: clamp(72px, 9vw, 110px); margin-bottom: .8rem; }}
.portada h1 {{
  font-size: clamp(1.6rem, 3vw, 2.6rem); font-weight: 800; margin: 0;
  /* Con el texto recortado al degradado (background-clip), lo que sale de la caja no se pinta:
     interlineado y margen inferior holgados para no cortar la «g» ni la «p». */
  line-height: 1.3; padding-bottom: .12em;
}}
/* El tooltip del mapa no se corta en el borde del mapa: puede salir por encima de la página
/* (deck.gl lo mete en la capa de widgets, que lo recorta con overflow: hidden). */
[data-testid="stDeckGlJsonChart"] .deck-widgets-root > div {{ overflow: visible !important; }}
.portada .subtitulo {{ opacity: .75; margin: .6rem 0 1.6rem; font-size: 1.05rem; }}
.cabecera-seccion .numero {{ color: {CIAN}; font-weight: 700; }}
.cabecera-seccion {{ margin-bottom: .8rem; scroll-margin-top: 4.5rem; }}
.cabecera-seccion .numero {{ font-size: .8rem; letter-spacing: .2em; }}
.cabecera-seccion h2 {{ margin: .1rem 0 .2rem; font-size: 1.7rem; font-weight: 800; padding: 0; }}
.cabecera-seccion p {{ opacity: .7; margin: 0; }}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
}}
"""


def css() -> str:
    """Bloque ``<style>`` con todo el CSS del dashboard (para ``st.html``)."""
    return f"<style>{_CSS}</style>"


NOMBRE_PROYECTO = "Emplaza"
ESLOGAN = "Elige con datos dónde vivirán tus datos"
RECURSOS = Path(__file__).parent / "recursos"
#: Logo para fondo oscuro (el del dashboard) e icono de la pestaña del navegador (Streamlit no
#: acepta SVG como ``page_icon``, por eso va en PNG).
LOGO_OSCURO = RECURSOS / "logo_emplaza_oscuro.svg"
ICONO_PESTANA = RECURSOS / "icono_emplaza.png"
SUBTITULO_PORTADA = "8.132 municipios · nota de 1 a 10 · CAPEX y OPEX"


@dataclass(frozen=True)
class Seccion:
    """Una sección numerada de la página (``ancla`` es su ``id`` para la navegación)."""

    ancla: str
    titulo: str
    subtitulo: str


SECCIONES: tuple[Seccion, ...] = (
    Seccion("mapa", "Explora el mapa", "Haz clic en un municipio o búscalo para ver su nota y sus costes"),
    Seccion("ranking", "Los mejores municipios", "Ranking con la nota, la puntuación y el rango de puestos"),
    Seccion("simulador", "Simulador de costes", "Consumo, coste de la energía y huella de un municipio"),
)  # fmt: skip


def portada_html() -> str:
    """Portada: logo, eslogan con degradado animado y subtítulo (las secciones se recorren
    bajando). El logo va como imagen en ``data:`` para no depender de servir archivos."""
    logo = base64.b64encode(LOGO_OSCURO.read_bytes()).decode("ascii")
    return (
        f'<div class="portada"><img class="logo" alt="{NOMBRE_PROYECTO}" '
        f'src="data:image/svg+xml;base64,{logo}">'
        f'<h1 class="titulo-aurora">{html.escape(t(ESLOGAN))}</h1>'
        f'<p class="subtitulo">{html.escape(t(SUBTITULO_PORTADA))}</p></div>'
    )


def cabecera_seccion_html(numero: int, seccion: Seccion) -> str:
    """Cabecera numerada de una sección, con su ancla."""
    return (
        f'<div id="{seccion.ancla}" class="cabecera-seccion">'
        f'<span class="numero">{numero:02d}</span><h2>{html.escape(t(seccion.titulo))}</h2>'
        f"<p>{html.escape(t(seccion.subtitulo))}</p></div>"
    )


def tema_plotly(figura: go.Figure) -> go.Figure:
    """Fondo transparente, texto claro y rejilla suave (para que el gráfico encaje en Aurora)."""
    ejes = {"gridcolor": REJILLA, "zerolinecolor": REJILLA}
    figura.update_layout(
        paper_bgcolor=TRANSPARENTE,
        plot_bgcolor=TRANSPARENTE,
        font={"color": TEXTO, "family": TIPOGRAFIA},
        polar={
            "bgcolor": TRANSPARENTE,
            "radialaxis": {"gridcolor": REJILLA, "linecolor": REJILLA},
            "angularaxis": {"gridcolor": REJILLA, "linecolor": REJILLA},
        },
    )
    figura.update_xaxes(**ejes)
    figura.update_yaxes(**ejes)
    return figura
