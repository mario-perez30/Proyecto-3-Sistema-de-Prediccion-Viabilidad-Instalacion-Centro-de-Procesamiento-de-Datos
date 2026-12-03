"""Estilo «Aurora» del dashboard: paleta, CSS global y piezas de HTML (sin lógica de datos).

Todo el aspecto visual vive aquí para que :mod:`cpd.dashboard` solo tenga que llamar a estas
funciones. Las animaciones son solo CSS (sin JavaScript): si el navegador no soporta alguna,
el contenido se ve igual, sin animar. Con ``prefers-reduced-motion`` se desactivan todas.
"""

from __future__ import annotations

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

/* Tarjetas de cristal */
[data-testid="stMetric"], [class*="st-key-seccion_"] {{
  background: {CRISTAL};
  border: 1px solid {BORDE_CRISTAL};
  border-radius: 16px;
  backdrop-filter: blur(10px);
  transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease;
}}
[data-testid="stMetric"] {{ padding: .8rem 1rem; }}
[data-testid="stMetric"]:hover {{
  transform: translateY(-2px);
  border-color: rgba(167, 139, 250, .45);
  box-shadow: 0 12px 30px -14px rgba(167, 139, 250, .55);
}}
[class*="st-key-seccion_"] {{ padding: 1.4rem 1.6rem; margin: 1.6rem 0; scroll-margin-top: 4.5rem; }}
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

/* Aparición de cada sección al llegar a ella (Chrome y Edge; el resto la ve sin animar) */
@supports (animation-timeline: view()) {{
  [class*="st-key-seccion_"] {{
    animation: subir linear both;
    animation-timeline: view();
    animation-range: entry 0% cover 25%;
  }}
}}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
}}
"""


def css() -> str:
    """Bloque ``<style>`` con todo el CSS del dashboard (para ``st.html``)."""
    return f"<style>{_CSS}</style>"
