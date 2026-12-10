import re

from cpd import estilo


def test_css_es_un_bloque_style_con_la_paleta():
    css = estilo.css()
    assert css.startswith("<style>") and css.endswith("</style>")
    for color in ("#0b0b18", "#3b1d6e", "#0b4b5e", "#a78bfa", "#22d3ee", "#f472b6"):
        assert color in css


def test_la_aparicion_al_hacer_scroll_solo_existe_si_el_navegador_la_soporta():
    css = estilo.css()
    inicio = css.index("@supports (animation-timeline: view())")
    assert css.count("animation-timeline") == css[inicio:].count("animation-timeline")


def test_respeta_prefers_reduced_motion():
    css = estilo.css()
    bloque = css[css.index("@media (prefers-reduced-motion: reduce)") :]
    assert "animation: none" in bloque


def test_ninguna_animacion_dura_un_segundo_o_mas():
    duraciones = [float(s) for s in re.findall(r"(\d*\.?\d+)s\b", estilo.css())]
    assert duraciones and max(duraciones) < estilo.DURACION_MAX_S


def test_sin_recursos_remotos():
    assert "http" not in estilo.css() and "@import" not in estilo.css()


def test_las_tres_secciones_van_en_orden_y_sin_barra_de_navegacion():
    assert [s.ancla for s in estilo.SECCIONES] == ["mapa", "ranking", "simulador"]
    assert "nav-aurora" not in estilo.css()


def test_cabecera_de_seccion_numerada_con_ancla():
    html = estilo.cabecera_seccion_html(1, estilo.SECCIONES[0])
    assert 'id="mapa"' in html and "01" in html and "Explora el mapa" in html


def test_al_saltar_a_una_seccion_la_barra_fija_no_tapa_su_titulo():
    assert any("scroll-margin-top" in c for c in _reglas(estilo.css(), ".cabecera-seccion"))


def test_tema_plotly_deja_el_fondo_transparente_y_el_texto_claro():
    import plotly.graph_objects as go

    figura = estilo.tema_plotly(go.Figure(go.Scatterpolar(r=[1, 2], theta=["a", "b"])))
    assert figura.layout.paper_bgcolor == estilo.TRANSPARENTE
    assert figura.layout.plot_bgcolor == estilo.TRANSPARENTE
    assert figura.layout.polar.bgcolor == estilo.TRANSPARENTE
    assert figura.layout.font.color == estilo.TEXTO


def _reglas(css: str, selector: str) -> list[str]:
    """Cuerpos de las reglas más internas cuyo selector contiene ``selector`` (también dentro
    de ``@supports`` o ``@media``)."""
    return [m.group(2) for m in re.finditer(r"([^{}]*)\{([^{}]*)\}", css) if selector in m.group(1)]


def test_las_secciones_no_rompen_la_pantalla_completa_de_tablas_y_graficos():
    # backdrop-filter o transform en un ancestro encierran los elementos fijos de la pantalla
    # completa de Streamlit dentro de la tarjeta (comprobado: el marco quedaba en 968x419), y
    # una animación crea un contexto de apilamiento que deja la barra y otras secciones encima.
    for cuerpo in _reglas(estilo.css(), "st-key-seccion_"):
        for propiedad in ("backdrop-filter", "transform", "animation"):
            assert propiedad not in cuerpo


def test_las_cabeceras_de_seccion_aparecen_al_hacer_scroll():
    cuerpos = _reglas(estilo.css(), ".cabecera-seccion")
    assert any("animation-timeline: view()" in c for c in cuerpos)


def test_portada_solo_con_titulo_y_sin_cifras():
    assert "cifra" not in estilo.portada_html() and "cifra" not in estilo.css()


def test_la_portada_lleva_el_logo_y_el_eslogan():
    portada = estilo.portada_html()

    assert 'alt="Emplaza"' in portada and "data:image/svg+xml;base64," in portada
    assert estilo.ESLOGAN in portada


def test_los_recursos_del_logo_existen():
    for recurso in (estilo.LOGO_OSCURO, estilo.ICONO_PESTANA):
        assert recurso.is_file()
