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


def test_la_app_completa_arranca_sin_excepciones():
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

    at = AppTest.from_file(str(raiz / "app.py"), default_timeout=180).run()

    assert not at.exception
    assert len(at.get("html")) >= 7  # portada, barra de navegación y 5 cabeceras
