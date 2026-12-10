"""Test de la barra lateral de costes y de los gráficos de la ficha (sin datos reales)."""

from __future__ import annotations

import pandas as pd
from streamlit.testing.v1 import AppTest

from cpd import dashboard_mapa, graficos_ficha


def _app() -> None:
    import streamlit as st

    from cpd import dashboard_mapa

    st.session_state.setdefault(dashboard_mapa.CLAVE_POTENCIA, 50.0)
    st.session_state.setdefault(dashboard_mapa.CLAVE_CARGA, 0.75)
    st.sidebar.number_input("Potencia", 1.0, 1000.0, step=5.0, key=dashboard_mapa.CLAVE_POTENCIA)
    st.sidebar.slider("Carga", 0.3, 1.0, step=0.05, key=dashboard_mapa.CLAVE_CARGA)
    dashboard_mapa.selector_tamano(st.sidebar)
    st.sidebar.slider("PUE", 1.05, 2.0, step=0.01, key=dashboard_mapa.CLAVE_PUE)
    tier, refrigeracion = dashboard_mapa.controles_tecnicos(st.sidebar)
    st.write(dashboard_mapa.controles_economicos(st.sidebar, tier, refrigeracion))


def test_la_seccion_de_costes_arranca_sin_excepciones_y_con_valores_iniciales():
    at = AppTest.from_function(_app).run()

    assert not at.exception
    assert at.sidebar.selectbox(key="costes_tier").value == "III"
    assert at.sidebar.selectbox(key="costes_refrigeracion__es").value == "aire"


def test_el_preset_rellena_potencia_carga_tier_y_refrigeracion():
    at = AppTest.from_function(_app).run()

    at.sidebar.selectbox(key="costes_preset__es").select("hyperscale").run()

    assert not at.exception
    assert at.sidebar.number_input(key="potencia").value == 100.0
    assert at.sidebar.slider(key="carga").value == 0.8
    assert at.sidebar.selectbox(key="costes_tier").value == "III"
    assert at.sidebar.selectbox(key="costes_refrigeracion__es").value == "evaporativa"


def test_graficos_de_la_ficha_se_construyen():
    serie = pd.DataFrame(
        {
            "anio": [2027, 2028],
            "opex_total": [2e6, 2.1e6],
            "opex_bajo": [1.5e6, 1.6e6],
            "opex_alto": [2.5e6, 2.7e6],
        }
    )

    radar = graficos_ficha.grafico_radar({"clima": 50.0, "energia": 70.0, "agua": 20.0})
    barras = graficos_ficha.grafico_partidas({"energia": 2e6, "agua": 1e5})
    linea = graficos_ficha.grafico_opex(serie)

    assert len(radar.data[0].r) == 4  # se cierra el polígono
    assert list(barras.data[0].y) == ["Agua", "Energía"]  # de menor a mayor
    assert len(linea.data) == 3


def _feature(codigo: str) -> dict:
    return {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
        "properties": {"codigo_ine": codigo, "nombre": "X", "texto": "", "color": [1, 2, 3, 4]},
    }


def test_el_mapa_dibuja_la_frontera_de_cada_municipio():
    import json

    from cpd import dashboard_mapa

    capas = json.loads(dashboard_mapa.especificacion_json([_feature("28079")]))["layers"]

    (municipios,) = [c for c in capas if c["id"] == "municipios"]
    assert municipios["stroked"] is True
    assert "properties.borde" in municipios["getLineColor"]


def test_el_mapa_del_ranking_anade_los_cpd_existentes_y_acepta_una_vista_propia():
    import json

    from cpd import dashboard_mapa

    existentes = pd.DataFrame(
        {"nombre": ["A", "sin coordenadas"], "lat": [40.4, None], "lon": [-3.7, None]}
    )
    puntos = dashboard_mapa.puntos_cpd_existentes(existentes)
    especificacion = json.loads(
        dashboard_mapa.especificacion_json([_feature("28079")], puntos, (40.0, -3.0, 6.5))
    )

    assert [p["nombre"] for p in puntos] == ["A"]
    assert [c["id"] for c in especificacion["layers"]] == [
        "marco_canarias",
        "municipios",
        "cpd_existentes",
    ]
    assert especificacion["initialViewState"]["zoom"] == 6.5


def test_ninguna_capa_usa_unidades_en_texto():
    # pydeck convierte los textos en expresiones ("@@=pixels"); deck.gl las ignoraría.
    import json

    from cpd import dashboard_mapa

    puntos = [{"lat": 40.0, "lon": -3.0, "nombre": "A", "texto": "t"}]
    especificacion = dashboard_mapa.especificacion_json([_feature("28079")], puntos)

    assert "@@=pixels" not in especificacion
    assert "@@=meters" not in especificacion
    (cpd,) = [c for c in json.loads(especificacion)["layers"] if c["id"] == "cpd_existentes"]
    assert cpd["radiusMaxPixels"] == 8


def test_el_modo_daltonico_cambia_a_viridis_y_la_leyenda_lo_refleja():
    from cpd import dashboard_mapa, mapa

    assert dashboard_mapa.rampa_escala(False) == mapa.RAMPA_SEMAFORO
    assert dashboard_mapa.rampa_escala(True) == mapa.RAMPA_DALTONICO
    leyenda = dashboard_mapa.leyenda_html(mapa.RAMPA_DALTONICO, (22.8, 80.4))
    assert "rgb(68, 1, 84)" in leyenda
    assert "Menos viable (22,8)" in leyenda and "Más viable (80,4)" in leyenda


def _app_daltonico() -> None:
    import streamlit as st

    from cpd import dashboard_mapa

    dashboard_mapa.selector_daltonico(st)
    st.markdown(
        "viridis"
        if dashboard_mapa.rampa_actual() == dashboard_mapa.mapa.RAMPA_DALTONICO
        else "semaforo"
    )


def test_el_interruptor_daltonico_cambia_la_escala_del_mapa():
    at = AppTest.from_function(_app_daltonico).run()
    assert not at.exception
    assert at.markdown[0].value == "semaforo"  # por defecto

    at.toggle(key=dashboard_mapa.CLAVE_DALTONICO).set_value(True).run()

    assert at.markdown[0].value == "viridis"


def test_las_variables_sin_dato_se_muestran_con_su_descripcion():
    from cpd import dashboard_mapa

    texto = dashboard_mapa.texto_variables_sin_dato("crecimiento_10a_pct, peso_cpd_red_ccaa_pct")

    assert texto == (
        "crecimiento de la población en 10 años (%); "
        "consumo del cpd sobre la demanda de su comunidad (%)"
    )
    assert dashboard_mapa.texto_variables_sin_dato("desconocida") == "desconocida"


def test_sin_cpd_existentes_no_hay_puntos():
    vacia = pd.DataFrame(columns=["nombre", "ciudad", "lat", "lon"])
    assert dashboard_mapa.puntos_cpd_existentes(vacia) == []


def test_el_mapa_con_puntos_lleva_la_capa_de_cpd():
    features = [{"type": "Feature", "geometry": None, "properties": {"codigo_ine": "1"}}]
    puntos = [{"lat": 40.0, "lon": -3.0, "nombre": "X", "texto": "CPD"}]
    especificacion = dashboard_mapa.especificacion_json(features, puntos)
    assert '"cpd_existentes"' in especificacion


def test_el_interruptor_de_cpd_existentes_esta_en_el_mapa():
    assert dashboard_mapa.CLAVE_MOSTRAR_CPD == "mapa_mostrar_cpd"
    assert not hasattr(dashboard_mapa, "dibujar_mapa_ranking")


def test_los_graficos_de_la_ficha_usan_el_tema_aurora():
    from cpd import estilo

    radar = graficos_ficha.grafico_radar({"clima": 50.0, "energia": 70.0, "agua": 20.0})
    barras = graficos_ficha.grafico_partidas({"energia": 2e6})
    for figura in (radar, barras):
        assert figura.layout.paper_bgcolor == estilo.TRANSPARENTE


def test_el_pue_inicial_es_el_de_la_refrigeracion_inicial():
    from cpd import ficha_costes

    at = AppTest.from_function(_app).run()

    assert at.sidebar.slider(key="pue").value == ficha_costes.pue_de_refrigeracion("aire")


def test_cambiar_la_refrigeracion_pone_su_pue_tipico():
    at = AppTest.from_function(_app).run()

    at.sidebar.selectbox(key="costes_refrigeracion__es").select("inmersion").run()

    assert not at.exception
    assert at.sidebar.slider(key="pue").value == 1.08


def test_el_tamano_de_referencia_tambien_ajusta_el_pue():
    at = AppTest.from_function(_app).run()

    at.sidebar.selectbox(key="costes_preset__es").select("hyperscale").run()

    assert at.sidebar.slider(key="pue").value == 1.25  # evaporativa


def test_los_cpd_reales_se_pintan_en_rosa_aurora_con_borde_blanco():
    import json

    features = [{"type": "Feature", "geometry": None, "properties": {"codigo_ine": "1"}}]
    puntos = [{"lat": 40.0, "lon": -3.0, "nombre": "X", "texto": "CPD"}]
    capas = json.loads(dashboard_mapa.especificacion_json(features, puntos))["layers"]
    (capa,) = [c for c in capas if c["id"] == "cpd_existentes"]
    assert capa["getFillColor"][:3] == [244, 114, 182]  # estilo.ROSA (#f472b6)
    assert capa["getLineColor"][:3] == [255, 255, 255]


def _app_refrigeracion_con_idioma() -> None:
    import streamlit as st

    from cpd import dashboard_mapa, idioma

    idioma.establecer(st.session_state.get("idioma", "es"))
    _, refrigeracion = dashboard_mapa.controles_tecnicos(st.sidebar)
    st.write(refrigeracion)


def test_al_cambiar_de_idioma_el_desplegable_se_traduce_y_conserva_lo_elegido():
    at = AppTest.from_function(_app_refrigeracion_con_idioma).run()
    at.sidebar.selectbox(key=dashboard_mapa.clave_widget("costes_refrigeracion", "es")).select(
        "inmersion"
    ).run()

    at.session_state["idioma"] = "en"
    at.run()

    assert not at.exception
    desplegable = at.sidebar.selectbox(
        key=dashboard_mapa.clave_widget("costes_refrigeracion", "en")
    )
    assert desplegable.value == "inmersion"
    assert "Immersion" in desplegable.options
    assert at.session_state["costes_refrigeracion"] == "inmersion"


def test_el_mapa_no_deja_alejarse_ni_salir_de_espana():
    import json

    from cpd import dashboard_mapa, mapa

    vista = json.loads(dashboard_mapa.especificacion_json([_feature("28079")]))["initialViewState"]
    assert vista["minZoom"] == mapa.ZOOM_MINIMO
    assert vista["maxBounds"] == [list(esquina) for esquina in mapa.LIMITES_MAPA]


def test_canarias_se_dibujan_dentro_de_su_recuadro_y_el_resto_no_se_mueve():
    from cpd import mapa

    tenerife = {
        "type": "Feature",
        "properties": {"codigo_ine": "38038"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[-16.3, 28.4], [-16.2, 28.5], [-16.3, 28.4]]],
        },
    }
    madrid = _feature("28079")
    recolocadas = mapa.recolocar_canarias([tenerife, madrid])

    oeste, sur, este, norte = mapa.MARCO_CANARIAS
    for lon, lat in recolocadas[0]["geometry"]["coordinates"][0]:
        assert oeste < lon < este and sur < lat < norte
    assert recolocadas[1]["geometry"] == madrid["geometry"]
    assert tenerife["geometry"]["coordinates"][0][0] == [-16.3, 28.4]  # sin tocar el original


def test_un_cpd_en_canarias_tambien_va_al_recuadro():
    from cpd import mapa

    lat, lon = mapa.recolocar_punto(28.1, -15.4)  # Las Palmas
    oeste, sur, este, norte = mapa.MARCO_CANARIAS
    assert oeste < lon < este and sur < lat < norte
    assert mapa.recolocar_punto(40.4, -3.7) == (40.4, -3.7)
