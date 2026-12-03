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
    ajustes = dashboard_mapa.seccion_costes()
    st.write(ajustes)


def test_la_seccion_de_costes_arranca_sin_excepciones_y_con_valores_iniciales():
    at = AppTest.from_function(_app).run()

    assert not at.exception
    assert at.sidebar.selectbox(key="costes_tier").value == "III"
    assert at.sidebar.selectbox(key="costes_refrigeracion").value == "aire"


def test_el_preset_rellena_potencia_carga_tier_y_refrigeracion():
    at = AppTest.from_function(_app).run()

    at.sidebar.selectbox(key="costes_preset").select("hyperscale").run()

    assert not at.exception
    assert at.sidebar.number_input(key="potencia").value == 100.0
    assert at.sidebar.slider(key="carga").value == 0.8
    assert at.sidebar.selectbox(key="costes_tier").value == "III"
    assert at.sidebar.selectbox(key="costes_refrigeracion").value == "evaporativa"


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

    capas = json.loads(dashboard_mapa.especificacion_json([_feature("28079")], "Canarias"))[
        "layers"
    ]

    assert len(capas) == 1
    assert capas[0]["stroked"] is True
    assert "properties.borde" in capas[0]["getLineColor"]


def test_el_mapa_del_ranking_anade_los_cpd_existentes_y_acepta_una_vista_propia():
    import json

    from cpd import dashboard_mapa

    existentes = pd.DataFrame(
        {"nombre": ["A", "sin coordenadas"], "lat": [40.4, None], "lon": [-3.7, None]}
    )
    puntos = dashboard_mapa.puntos_cpd_existentes(existentes)
    especificacion = json.loads(
        dashboard_mapa.especificacion_json([_feature("28079")], (40.0, -3.0, 6.5), puntos)
    )

    assert [p["nombre"] for p in puntos] == ["A"]
    assert [c["id"] for c in especificacion["layers"]] == ["municipios", "cpd_existentes"]
    assert especificacion["initialViewState"]["zoom"] == 6.5


def test_ninguna_capa_usa_unidades_en_texto():
    # pydeck convierte los textos en expresiones ("@@=pixels"); deck.gl las ignoraría.
    import json

    from cpd import dashboard_mapa

    puntos = [{"lat": 40.0, "lon": -3.0, "nombre": "A", "texto": "t"}]
    especificacion = dashboard_mapa.especificacion_json([_feature("28079")], "Canarias", puntos)

    assert "@@=pixels" not in especificacion
    assert "@@=meters" not in especificacion
    assert json.loads(especificacion)["layers"][1]["radiusMaxPixels"] == 8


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

    dashboard_mapa.selector_daltonico()
    st.markdown(
        "viridis"
        if dashboard_mapa.rampa_actual() == dashboard_mapa.mapa.RAMPA_DALTONICO
        else "semaforo"
    )


def test_el_interruptor_de_la_barra_lateral_cambia_la_escala_de_los_mapas():
    at = AppTest.from_function(_app_daltonico).run()
    assert not at.exception
    assert at.markdown[0].value == "semaforo"  # por defecto

    at.sidebar.toggle[0].set_value(True).run()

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
    especificacion = dashboard_mapa.especificacion_json(features, "Península y Baleares", puntos)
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
