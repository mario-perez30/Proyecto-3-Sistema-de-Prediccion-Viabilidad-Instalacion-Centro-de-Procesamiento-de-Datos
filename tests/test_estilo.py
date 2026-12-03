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
