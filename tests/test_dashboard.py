import pandas as pd

from cpd import dashboard


def test_los_filtros_de_habitantes_empiezan_desactivados():
    assert dashboard.POBLACION_MINIMA_DEFECTO == 0


def _app_interruptor_sin_cpd() -> None:
    from cpd import dashboard_mapa

    dashboard_mapa._controles_mapa(["clima", "energia"], hay_cpd=False)


def test_sin_cpd_existentes_el_interruptor_esta_desactivado():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_app_interruptor_sin_cpd, default_timeout=30).run()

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
    # Portada y 3 cabeceras; sin barra de navegación ni cuadro de candidatos.
    assert len(at.get("html")) == 4
    assert not any("nav-aurora" in h.proto.body for h in at.get("html"))
    assert not any("cifra" in h.proto.body for h in at.get("html"))


def test_la_barra_lateral_muestra_lo_esencial_y_pliega_el_resto():
    at = _app_completa()

    assert [e.label for e in at.sidebar.expander] == [
        "Detalles técnicos del CPD",
        "Requisitos del CPD",
        "Costes",
        "Filtros",
    ]
    assert all(not e.proto.expanded for e in at.sidebar.expander)
    # Los peajes ya no se piden: el simulador usa los mismos supuestos que el modelo de costes.
    etiquetas = [n.label for n in at.number_input]
    assert not any(e.startswith("Peajes") for e in etiquetas)
    assert "Ingreso por alquiler de potencia (€/kW/mes)" in etiquetas
    assert "Modo daltónico" not in [t.label for t in at.sidebar.toggle]
    assert "Modo daltónico" in [t.label for t in at.main.toggle]


def test_la_app_completa_se_puede_ver_en_ingles_y_en_catalan():
    # Una app por idioma: AppTest recuerda los desplegables por su texto y, al traducirlo,
    # ya no encuentra la opción (el navegador la guarda por posición y no tiene ese problema).
    ingles = _app_completa("en")
    assert not ingles.exception
    assert [h.value for h in ingles.sidebar.header] == ["Data centre to build", "Area"]
    assert "Data centre requirements" in [e.label for e in ingles.sidebar.expander]

    catalan = _app_completa("ca")
    assert not catalan.exception
    assert [h.value for h in catalan.sidebar.header] == ["CPD a instal·lar", "Zona"]


def test_requisitos_imposibles_explican_que_filtro_relajar():
    at = _app_completa()
    at.sidebar.slider(key="requisito_renovable").set_value(100).run()

    assert not at.exception
    assert "Ningún municipio cumple" in at.warning[0].value
    assert "menos de 100 % de generación renovable" in at.markdown[-1].value


def test_los_requisitos_reducen_los_candidatos_con_su_motivo():
    _app_completa()  # se salta si no están los datos
    base = (50.0, 1.3, 0.75, 5_000, False)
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


def test_sin_pesos_en_la_barra_lateral_y_ranking_fijo_de_150():
    from cpd import mapa

    at = _app_completa()

    assert not at.exception
    etiquetas = {w.label for w in at.sidebar.slider}
    assert not etiquetas & set(mapa.ETIQUETA_DIMENSION.values())
    assert "Municipios en la tabla" not in {w.label for w in at.slider}
    tabla = at.dataframe[0].value
    assert len(tabla) == dashboard.MUNICIPIOS_EN_RANKING
    assert not {"puestos_p05_p95", "prob_top10", "parecido_mercado"} & set(tabla.columns)


def test_los_costes_del_municipio_van_debajo_del_mapa_a_todo_el_ancho():
    from cpd import dashboard_mapa

    at = _app_completa()
    at.session_state[dashboard_mapa.CLAVE_SELECCION] = "28006"  # Alcobendas
    at.run()

    assert not at.exception
    titulos = [m.value for m in at.main.markdown]
    assert any(v.startswith("### Costes en ") for v in titulos)
    # El CAPEX ya no está en la columna de la ficha: va en la fila de cuatro cifras de debajo.
    assert "CAPEX" in [m.label for m in at.main.metric]


def test_las_tablas_usan_nombres_legibles_y_el_ranking_cabe_a_lo_ancho():
    tabla = pd.DataFrame(columns=["nota_clima", "nota_energia", "dias_calor_35"])

    configuracion = dashboard.configuracion_columnas(tabla)

    assert configuracion["nota_clima"]["label"] == "Clima"
    assert configuracion["ranking"]["width"] == dashboard.ANCHO_PUESTO_PX
    assert configuracion["nota_clima"]["width"] == dashboard.ANCHO_DIMENSION_MINIMO_PX


def test_las_columnas_de_dimension_se_ensanchan_con_el_titulo():
    assert dashboard.ancho_columna_dimension("Conectividad") > dashboard.ancho_columna_dimension(
        "Agua"
    )


def test_la_comparacion_del_simulador_pone_los_municipios_en_columnas():
    tabla = pd.DataFrame(
        {
            "nombre": ["Getafe", "Abrera"],
            "provincia": ["Madrid", "Barcelona"],
            "ranking": [12, 1],
            "puntuacion": [80.25, 88.5],
            "nota_clima": [61.0, 77.0],
            "poblacion_50km": [6_500_000, 5_200_000],
        }
    )

    comparacion = dashboard.tabla_comparacion(tabla, tabla)

    assert list(comparacion.columns) == ["Getafe (Madrid)", "Abrera (Barcelona)"]
    assert list(comparacion.index) == [
        "Puesto",
        "Puntuación (0-100)",
        "Clima",
        "Habitantes a 50 km",
    ]
    assert comparacion.loc["Habitantes a 50 km", "Getafe (Madrid)"] == "6.500.000"


def test_sin_el_json_de_peeringdb_los_cpd_salen_de_la_tabla_procesada(tmp_path, monkeypatch):
    from cpd import config

    procesados = tmp_path / "processed"
    procesados.mkdir()
    pd.DataFrame(
        {
            "fuente": ["peeringdb", "osm"],
            "nombre": ["Equinix MD1", "Nave OSM"],
            "operador": [None, None],
            "lat": [40.4, 41.0],
            "lon": [-3.6, 2.0],
        }
    ).to_parquet(procesados / dashboard.CPD_PROCESADOS)
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")  # sin el JSON bruto
    monkeypatch.setattr(config, "PROCESSED_DIR", procesados)
    dashboard.cargar_cpd_existentes.clear()

    existentes = dashboard.cargar_cpd_existentes()

    dashboard.cargar_cpd_existentes.clear()
    assert existentes["nombre"].tolist() == ["Equinix MD1"]
    assert list(existentes.columns) == ["nombre", "ciudad", "lat", "lon"]
