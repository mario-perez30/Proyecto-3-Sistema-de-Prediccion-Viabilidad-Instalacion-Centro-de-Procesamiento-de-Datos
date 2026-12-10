"""Tests del parecido al mercado (probabilidad de M4 por municipio)."""

import numpy as np
import pandas as pd
import pytest

from cpd import mapa, mercado


def _probabilidades():
    return mercado.tabla_probabilidades(
        pd.Series(["01001", "28148", "08019", "41091"]),
        np.array([0.01, 0.90, 0.60, 0.05]),
        np.array([0, 1, 1, 0]),
    )


def test_el_percentil_ordena_como_la_probabilidad():
    tabla = _probabilidades()

    assert tabla[mercado.COLUMNA].tolist() == [25.0, 100.0, 75.0, 50.0]
    assert tabla["hay_cpd"].tolist() == [0, 1, 1, 0]


def test_longitudes_distintas_lanzan_error():
    with pytest.raises(ValueError, match="misma longitud"):
        mercado.tabla_probabilidades(pd.Series(["01001"]), np.array([0.1, 0.2]), np.array([0]))


def test_escribe_y_carga_conservando_el_codigo_ine(tmp_path):
    mercado.escribir(_probabilidades(), tmp_path)

    leida = mercado.cargar(tmp_path)

    assert leida[mercado.CLAVE].tolist() == ["01001", "28148", "08019", "41091"]


def test_sin_fichero_cargar_devuelve_none(tmp_path):
    assert mercado.cargar(tmp_path) is None


def test_anade_el_percentil_y_deja_nan_si_falta_el_municipio():
    tabla = pd.DataFrame({"codigo_ine": ["28148", "99999"]})

    con = mercado.anadir_a_tabla(tabla, _probabilidades())

    assert con[mercado.COLUMNA].iloc[0] == 100.0
    assert np.isnan(con[mercado.COLUMNA].iloc[1])
    assert mercado.anadir_a_tabla(tabla, None)[mercado.COLUMNA].isna().all()


@pytest.mark.parametrize(
    ("nota", "parecido", "clave"),
    [
        (8.5, 95.0, (True, True)),
        (8.0, 40.0, (True, False)),
        (5.0, 90.0, (False, True)),
        (4.0, 10.0, (False, False)),
    ],
)
def test_la_lectura_cruza_nota_y_parecido(nota, parecido, clave):
    assert mapa.lectura_mercado(nota, parecido) == mapa.LECTURAS_MERCADO[clave]


def test_sin_parecido_no_hay_lectura():
    assert mapa.lectura_mercado(8.0, None) is None
