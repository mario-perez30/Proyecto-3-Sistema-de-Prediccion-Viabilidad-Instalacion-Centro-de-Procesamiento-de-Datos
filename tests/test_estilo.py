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


def test_cifra_entera_lleva_el_valor_final_formateado_y_la_animacion():
    html = estilo.cifra_html(estilo.Cifra("Candidatos", 1293))
    assert 'aria-label="Candidatos: 1.293"' in html
    assert "--fin: 1293" in html


def test_cifra_con_decimales_cuenta_en_decimas_y_muestra_coma():
    html = estilo.cifra_html(estilo.Cifra("Mejor nota", 8.5, decimales=1))
    assert 'aria-label="Mejor nota: 8,5"' in html
    assert "--fin: 85" in html


def test_cifra_sin_valor_muestra_guion_sin_animacion():
    html = estilo.cifra_html(estilo.Cifra("Municipios con CPD", None))
    assert "—" in html and "--fin" not in html


def test_navegacion_enlaza_las_tres_secciones_para_el_usuario_final_en_orden():
    html = estilo.navegacion_html()
    posiciones = [html.index(f'href="#{s.ancla}"') for s in estilo.SECCIONES]
    assert posiciones == sorted(posiciones)
    assert [s.ancla for s in estilo.SECCIONES] == ["mapa", "ranking", "simulador"]


def test_cabecera_de_seccion_numerada_con_ancla():
    html = estilo.cabecera_seccion_html(1, estilo.SECCIONES[0])
    assert 'id="mapa"' in html and "01" in html and "Explora el mapa" in html


def test_portada_escapa_el_texto():
    html = estilo.portada_html([estilo.Cifra("<b>x</b>", 1)])
    assert "<b>x</b>" not in html


def test_las_variables_animadas_llegan_al_pseudoelemento_que_pinta_la_cifra():
    # El número se pinta en ::after; si --n, --a y --b no se heredan, se queda en 0.
    css = estilo.css()
    for variable in ("--n", "--a", "--b"):
        registro = css[css.index(f"@property {variable} ") :].split("}", 1)[0]
        assert "inherits: true" in registro


def test_al_saltar_a_una_seccion_la_barra_fija_no_tapa_su_titulo():
    assert any("scroll-margin-top" in c for c in _reglas(estilo.css(), ".cabecera-seccion"))


def test_tema_plotly_deja_el_fondo_transparente_y_el_texto_claro():
    import plotly.graph_objects as go

    figura = estilo.tema_plotly(go.Figure(go.Scatterpolar(r=[1, 2], theta=["a", "b"])))
    assert figura.layout.paper_bgcolor == estilo.TRANSPARENTE
    assert figura.layout.plot_bgcolor == estilo.TRANSPARENTE
    assert figura.layout.polar.bgcolor == estilo.TRANSPARENTE
    assert figura.layout.font.color == estilo.TEXTO


def test_la_barra_fija_queda_debajo_de_la_cabecera_de_streamlit():
    # Con top: 0 la cabecera de Streamlit (z-index mayor) tapa la barra y no recibe clics.
    css = estilo.css()
    regla = css[css.index(":has(.nav-aurora) {") :].split("}", 1)[0]
    assert f"top: {estilo.ALTURA_CABECERA_STREAMLIT}" in regla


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


def test_las_cifras_animadas_usan_los_separadores_del_idioma():
    from cpd import idioma

    try:
        idioma.establecer("en")
        miles = estilo.cifra_html(estilo.Cifra("Candidatos", 1293))
        decimal = estilo.cifra_html(estilo.Cifra("Mejor nota", 8.5, decimales=1))
    finally:
        idioma.establecer(idioma.POR_DEFECTO)
    assert "--sep: ','" in miles and 'aria-label="Candidates: 1,293"' in miles
    assert "--sep: '.'" in decimal
    castellano = estilo.cifra_html(estilo.Cifra("Candidatos", 1293))
    assert "--sep: '.'" in castellano
    assert "counter(a) var(--sep) counter(b" in estilo.css()
