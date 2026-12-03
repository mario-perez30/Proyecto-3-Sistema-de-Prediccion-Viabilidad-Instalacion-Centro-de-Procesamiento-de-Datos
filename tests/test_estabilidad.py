import numpy as np
import pandas as pd
import pytest

from cpd import estabilidad


def _tabla() -> pd.DataFrame:
    # A domina en todo; B y C empatan en total pero con perfiles opuestos; D excluido.
    return pd.DataFrame(
        {
            "codigo_ine": ["A", "B", "C", "D"],
            "nota_x": [90.0, 80.0, 20.0, 99.0],
            "nota_y": [90.0, 20.0, 80.0, 99.0],
            "excluido": [False, False, False, True],
            "ranking": [1, 2, 2, pd.NA],
        }
    )


def test_los_pesos_sorteados_son_positivos_suman_1_y_rodean_a_los_oficiales():
    pesos = estabilidad.pesos_simulados({"x": 0.75, "y": 0.25, "z": 0.0}, 2_000)

    assert list(pesos.columns) == ["x", "y"]  # los pesos 0 no participan
    np.testing.assert_allclose(pesos.sum(axis=1), 1.0)
    assert (pesos > 0).all().all()
    assert pesos.mean().round(2).tolist() == [0.75, 0.25]


def test_un_municipio_que_domina_en_todas_las_dimensiones_siempre_es_primero():
    resultado = estabilidad.estabilidad(_tabla(), {"x": 0.5, "y": 0.5}, simulaciones=300)

    a = resultado.set_index("codigo_ine").loc["A"]
    assert a["puesto_p05"] == a["puesto_p95"] == 1
    assert a["prob_top10"] == 1.0
    assert "D" not in set(resultado["codigo_ine"])  # solo candidatos


def test_los_perfiles_opuestos_se_reparten_el_segundo_puesto():
    resultado = estabilidad.estabilidad(_tabla(), {"x": 0.5, "y": 0.5}, simulaciones=2_000)
    puestos = resultado.set_index("codigo_ine")

    assert puestos.loc["B", "puesto_p05"] == 2
    assert puestos.loc["B", "puesto_p95"] == 3
    assert puestos.loc["B", "puesto_p50"] == pytest.approx(puestos.loc["C", "puesto_p50"], abs=1)


def test_es_reproducible_con_la_misma_semilla():
    a = estabilidad.estabilidad(_tabla(), {"x": 0.5, "y": 0.5}, simulaciones=100, semilla=3)
    b = estabilidad.estabilidad(_tabla(), {"x": 0.5, "y": 0.5}, simulaciones=100, semilla=3)

    pd.testing.assert_frame_equal(a, b)


def test_sin_pesos_positivos_falla():
    with pytest.raises(ValueError):
        estabilidad.pesos_simulados({"x": 0.0})


def test_anadir_a_tabla_da_rango_de_puestos_solo_a_los_candidatos():
    tabla = pd.DataFrame(
        {
            "codigo_ine": ["A", "B", "C", "D"],
            "excluido": [False, False, False, True],
            "ranking": pd.array([1, 2, 3, pd.NA], dtype="Int64"),
            "nota_clima": [90.0, 50.0, 10.0, 99.0],
            "nota_agua": [80.0, 50.0, 20.0, 99.0],
        }
    )
    resultado = estabilidad.anadir_a_tabla(tabla, {"clima": 0.5, "agua": 0.5}, simulaciones=50)
    assert list(resultado.columns[-3:]) == ["puesto_p05", "puesto_p95", "prob_top10"]
    assert resultado.loc[0, "puesto_p05"] == 1 and resultado.loc[0, "puesto_p95"] == 1
    assert resultado.loc[3, ["puesto_p05", "puesto_p95", "prob_top10"]].isna().all()
    assert len(resultado) == len(tabla) and "puesto_p05" not in tabla
