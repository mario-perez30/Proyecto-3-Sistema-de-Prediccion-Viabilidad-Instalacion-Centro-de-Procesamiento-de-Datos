"""Estilo «Aurora» del dashboard: paleta, CSS global y piezas de HTML (sin lógica de datos).

Todo el aspecto visual vive aquí para que :mod:`cpd.dashboard` solo tenga que llamar a estas
funciones. Las animaciones son solo CSS (sin JavaScript): si el navegador no soporta alguna,
el contenido se ve igual, sin animar. Con ``prefers-reduced-motion`` se desactivan todas.
"""

from __future__ import annotations

import html
from collections.abc import Sequence
from dataclasses import dataclass

import plotly.graph_objects as go

from cpd.formatos import SIN_DATO, fmt_num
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
#: Alto de la cabecera fija de Streamlit (menú y «Deploy»): la barra de navegación se pega
#: justo debajo para no quedar tapada.
ALTURA_CABECERA_STREAMLIT = "3.75rem"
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
[data-testid="stHeader"] {{ background: transparent; }}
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
[class*="st-key-seccion_"] {{ padding: 1.4rem 1.6rem; margin: 1.6rem 0; }}
[data-testid="stMetricValue"] {{
  background: linear-gradient(135deg, {VIOLETA}, {CIAN});
  -webkit-background-clip: text; background-clip: text; color: transparent;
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

/* Portada, navegación y cabeceras de sección */
.portada {{ text-align: center; padding: 2.6rem 1rem 1.2rem; }}
.portada h1 {{ font-size: clamp(2rem, 4.5vw, 3.4rem); font-weight: 800; margin: 0; line-height: 1.1; }}
.portada .subtitulo {{ opacity: .75; margin: .6rem 0 1.6rem; font-size: 1.05rem; }}
.cifras {{ display: flex; gap: 1rem; justify-content: center; flex-wrap: wrap; }}
.cifra {{
  min-width: 11rem; padding: 1rem 1.4rem; border-radius: 16px;
  background: {CRISTAL}; border: 1px solid {BORDE_CRISTAL}; backdrop-filter: blur(10px);
}}
.cifra-etiqueta {{ font-size: .75rem; text-transform: uppercase; letter-spacing: .1em; opacity: .7; }}
.cifra-valor, .cifra-vacia {{
  font-size: 2.2rem; font-weight: 800;
  background: linear-gradient(135deg, {VIOLETA}, {CIAN});
  -webkit-background-clip: text; background-clip: text; color: transparent;
}}
[data-testid="stElementContainer"]:has(.nav-aurora) {{ position: sticky; top: {ALTURA_CABECERA_STREAMLIT}; z-index: 50; }}
.nav-aurora {{
  display: flex; gap: .4rem; justify-content: center; flex-wrap: wrap; padding: .55rem;
  background: rgba(11, 11, 24, .7); backdrop-filter: blur(12px);
  border: 1px solid {BORDE_CRISTAL}; border-radius: 999px;
}}
.nav-aurora a {{
  color: {TEXTO}; text-decoration: none; font-size: .85rem; padding: .35rem .9rem;
  border-radius: 999px; transition: background .25s ease;
}}
.nav-aurora a:hover {{ background: linear-gradient(90deg, rgba(124, 58, 237, .55), rgba(8, 145, 178, .55)); }}
.nav-aurora a span, .cabecera-seccion .numero {{ color: {CIAN}; font-weight: 700; }}
.cabecera-seccion {{ margin-bottom: .8rem; scroll-margin-top: 8.5rem; }}
.cabecera-seccion .numero {{ font-size: .8rem; letter-spacing: .2em; }}
.cabecera-seccion h2 {{ margin: .1rem 0 .2rem; font-size: 1.7rem; font-weight: 800; padding: 0; }}
.cabecera-seccion p {{ opacity: .7; margin: 0; }}

/* Cifras que cuentan hacia arriba (CSS: @property + counter) */
@property --n {{ syntax: "<integer>"; inherits: true; initial-value: 0; }}
@property --a {{ syntax: "<integer>"; inherits: true; initial-value: 0; }}
@property --b {{ syntax: "<integer>"; inherits: true; initial-value: 0; }}
@counter-style tres {{ system: extends decimal; pad: 3 "0"; }}
@keyframes contar {{ from {{ --n: 0; --a: 0; --b: 0; }} }}
.cifra-valor {{ --n: var(--fin); --a: var(--fin-a); --b: var(--fin-b); animation: contar .9s ease-out both; }}
.cifra-entera::after {{ counter-reset: n var(--n); content: counter(n); }}
/* --sep es el separador de miles o decimal del idioma ('.' o ','), puesto en cada cifra. */
.cifra-miles::after, .cifra-decimal::after {{
  counter-reset: a var(--a) b var(--b); content: counter(a) var(--sep) counter(b, tres);
}}
.cifra-decimal::after {{ content: counter(a) var(--sep) counter(b); }}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
}}
"""


def css() -> str:
    """Bloque ``<style>`` con todo el CSS del dashboard (para ``st.html``)."""
    return f"<style>{_CSS}</style>"


MILES = 1000
TITULO_PORTADA = "¿Dónde poner un centro de datos?"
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


@dataclass(frozen=True)
class Cifra:
    """Cifra destacada de la portada; ``valor`` ``None`` se muestra como «—»."""

    etiqueta: str
    valor: float | None
    decimales: int = 0


def cifra_html(cifra: Cifra) -> str:
    """Tarjeta con una cifra que cuenta hacia arriba (solo CSS) y su texto accesible."""
    etiqueta = html.escape(t(cifra.etiqueta))
    if cifra.valor is None:
        return (
            f'<div class="cifra" role="group" aria-label="{etiqueta}: {t("sin dato")}">'
            f'<div class="cifra-etiqueta">{etiqueta}</div><div class="cifra-vacia">{SIN_DATO}</div></div>'
        )
    if cifra.decimales not in (0, 1):
        raise ValueError("Las cifras animadas admiten 0 o 1 decimales")
    texto = fmt_num(cifra.valor, cifra.decimales)
    # Separadores del idioma, sacados del propio formato de números (1.234,5 o 1,234.5).
    miles, decimal = fmt_num(1234.5, 1)[1], fmt_num(1234.5, 1)[-2]
    if cifra.decimales == 1:
        fin = round(cifra.valor * 10)
        clase, variables = (
            "cifra-decimal",
            f"--fin: {fin}; --fin-a: {fin // 10}; --fin-b: {fin % 10}; --sep: '{decimal}'",
        )
    elif round(cifra.valor) >= MILES:
        fin = round(cifra.valor)
        clase, variables = (
            "cifra-miles",
            f"--fin: {fin}; --fin-a: {fin // MILES}; --fin-b: {fin % MILES}; --sep: '{miles}'",
        )
    else:
        clase, variables = "cifra-entera", f"--fin: {round(cifra.valor)}"
    return (
        f'<div class="cifra" role="group" aria-label="{etiqueta}: {texto}">'
        f'<div class="cifra-etiqueta">{etiqueta}</div>'
        f'<div class="cifra-valor {clase}" style="{variables}" aria-hidden="true"></div></div>'
    )


def portada_html(cifras: Sequence[Cifra]) -> str:
    """Portada: título con degradado animado, subtítulo y cifras clave."""
    tarjetas = "".join(cifra_html(c) for c in cifras)
    return (
        f'<div class="portada"><h1 class="titulo-aurora">{html.escape(t(TITULO_PORTADA))}</h1>'
        f'<p class="subtitulo">{html.escape(t(SUBTITULO_PORTADA))}</p>'
        f'<div class="cifras">{tarjetas}</div></div>'
    )


def navegacion_html(secciones: Sequence[Seccion] = SECCIONES) -> str:
    """Barra fija con un enlace a cada sección."""
    enlaces = "".join(
        f'<a href="#{s.ancla}"><span>{i:02d}</span> {html.escape(t(s.titulo))}</a>'
        for i, s in enumerate(secciones, start=1)
    )
    return f'<nav class="nav-aurora">{enlaces}</nav>'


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
