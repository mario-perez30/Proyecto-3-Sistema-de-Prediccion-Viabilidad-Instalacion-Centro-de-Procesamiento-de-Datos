import pandas as pd

from cpd import dashboard


def _tabla():
    return pd.DataFrame({"excluido": [False, False, True], "calificacion": [7.5, 8.5, 9.5]})


def test_cifras_de_portada_salen_de_los_candidatos_filtrados():
    cifras = dashboard.cifras_portada(_tabla(), {"municipios_con_cpd": 37})
    assert [(c.etiqueta, c.valor) for c in cifras] == [
        ("Candidatos", 2),
        ("Mejor nota", 8.5),
        ("Municipios con CPD", 37),
    ]
    assert cifras[1].decimales == 1


def test_sin_validacion_la_cifra_de_cpd_queda_vacia():
    assert dashboard.cifras_portada(_tabla(), {})[2].valor is None


def _app_interruptor_sin_cpd() -> None:
    from cpd import dashboard_mapa

    dashboard_mapa._controles_mapa(["clima", "energia"], hay_cpd=False)


def test_sin_cpd_existentes_el_interruptor_esta_desactivado():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_app_interruptor_sin_cpd).run()

    assert not at.exception
    assert at.toggle(key="mapa_mostrar_cpd").disabled


def _app_completa(idioma: str | None = None):
    """AppTest de ``app.py`` con los datos reales; se salta si no están descargados."""
    from pathlib import Path

    import pytest
    from streamlit.testing.v1 import AppTest

    from cpd import config

    necesarios = [
        config.PROCESSED_DIR / "municipios.parquet",
        config.PROCESSED_DIR / "mapa_municipios.geojson",
        config.RAW_DIR / "peeringdb" / "fac_ES.json",  # sin caché iría a la red
    ]
    if not all(Path(r).exists() for r in necesarios):
        pytest.skip("Faltan los datos procesados: ejecuta `python -m cpd descargar`")
    raiz = Path(__file__).resolve().parents[1]
    at = AppTest.from_file(str(raiz / "app.py"), default_timeout=180)
    if idioma:
        at.session_state["idioma"] = idioma
    return at.run()


def test_la_app_completa_arranca_sin_excepciones():
    at = _app_completa()

    assert not at.exception
    assert len(at.get("html")) == 5  # portada, barra de navegación y 3 cabeceras


def test_la_barra_lateral_muestra_lo_esencial_y_pliega_el_resto():
    at = _app_completa()

    assert [e.label for e in at.sidebar.expander] == [
        "Detalles técnicos del CPD",
        "Requisitos del CPD",
        "Costes",
        "Filtros",
        "Pesos de la nota",
    ]
    assert all(not e.proto.expanded for e in at.sidebar.expander)
    # Los peajes ya no se piden: el simulador usa los mismos supuestos que el modelo de costes.
    etiquetas = [n.label for n in at.number_input]
    assert not any(e.startswith("Peajes") for e in etiquetas)
    assert "Ingreso por alquiler de potencia (€/kW/mes)" in etiquetas
    assert "Modo daltónico" not in [t.label for t in at.sidebar.toggle]
    assert "Modo daltónico" in [t.label for t in at.main.toggle]


def test_sin_pendientes_no_se_muestra_el_aviso():
    assert dashboard.texto_pendientes({}) is None
    texto = dashboard.texto_pendientes({"agua": "falta agua_municipios.parquet"})
    assert "agua (falta agua_municipios.parquet)" in texto


def _app_pesos() -> None:
    import streamlit as st

    from cpd import dashboard

    st.write(dashboard.controles_pesos(st.sidebar))


def test_restablecer_vuelve_a_los_pesos_por_defecto():
    from streamlit.testing.v1 import AppTest

    from cpd import viabilidad

    at = AppTest.from_function(_app_pesos).run()
    at.sidebar.slider(key="peso_clima").set_value(0.9).run()
    assert at.sidebar.slider(key="peso_clima").value == 0.9

    at.sidebar.button(key="restablecer_pesos").click().run()

    assert not at.exception
    assert at.sidebar.slider(key="peso_clima").value == viabilidad.PESOS_DIMENSION["clima"]


def test_la_app_completa_se_puede_ver_en_ingles_y_en_catalan():
    # Una app por idioma: AppTest recuerda los desplegables por su texto y, al traducirlo,
    # ya no encuentra la opción (el navegador la guarda por posición y no tiene ese problema).
    ingles = _app_completa("en")
    assert not ingles.exception
    assert [h.value for h in ingles.sidebar.header] == ["Data centre to build", "Area"]
    assert "Score weights" in [e.label for e in ingles.sidebar.expander]

    catalan = _app_completa("ca")
    assert not catalan.exception
    assert [h.value for h in catalan.sidebar.header] == ["CPD a instal·lar", "Zona"]


def test_el_ranking_muestra_el_parecido_al_mercado_si_hay_validacion():
    from cpd import mercado

    if mercado.cargar() is None:
        import pytest

        pytest.skip("Falta models/validacion/probabilidad_municipios.csv: `python -m cpd validar`")
    at = _app_completa()

    ranking = at.dataframe[0].value
    assert mercado.COLUMNA in ranking.columns
    assert ranking[mercado.COLUMNA].between(0, mercado.PERCENTIL_MAXIMO).all()


def test_requisitos_imposibles_explican_que_filtro_relajar():
    at = _app_completa()
    at.sidebar.slider(key="requisito_renovable").set_value(100).run()

    assert not at.exception
    assert "Ningún municipio cumple" in at.warning[0].value
    assert "menos de 100 % de generación renovable" in at.markdown[-1].value


def test_los_requisitos_reducen_los_candidatos_con_su_motivo():
    _app_completa()  # se salta si no están los datos
    base = (50.0, 1.3, 0.75, 5_000, False, ())
    sin = dashboard.calcular(*base)
    con = dashboard.calcular(
        *base,
        requisitos=(
            ("latencia_maxima_ms", 1.0),
            ("wue_maximo", 0.8),
            ("refrigeracion", "adiabatica"),
        ),
    )

    assert (~con["excluido"]).sum() < (~sin["excluido"]).sum()
    motivos = set(con["motivo_exclusion"])
    assert "latencia al punto neutro de más de 1 ms" in motivos
    assert "WUE estimado por encima de 0,8 L/kWh" in motivos
