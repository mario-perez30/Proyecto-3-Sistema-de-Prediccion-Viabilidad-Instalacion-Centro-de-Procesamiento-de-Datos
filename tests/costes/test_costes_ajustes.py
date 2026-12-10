"""Tests de los ajustes por municipio: PUE, WUE, pendiente, sismicidad y emisiones."""

from __future__ import annotations

import numpy as np
import pytest

from cpd.costes.ajustes import (
    factor_emisiones,
    factor_pendiente,
    factor_sismico,
    pue_real,
    wue_real,
)
from cpd.costes.tipos import Refrigeracion

# Supuestos redondos: referencia 100 °C·día y 10 °C·día por °C de temperatura equivalente.


def test_pue_a_la_referencia_climatica_es_el_nominal(supuestos):
    pue = pue_real(np.array([100.0]), Refrigeracion.AIRE, 1.5, supuestos)
    assert pue[0] == pytest.approx(1.5)


def test_pue_sube_con_los_grados_dia_a_mano(supuestos):
    # aire: 1,5 + 0,01 * (200 - 100) / 10 = 1,6; con 0 °C·día: 1,5 - 0,1 = 1,4
    pue = pue_real(np.array([200.0, 0.0]), Refrigeracion.AIRE, 1.5, supuestos)
    assert pue == pytest.approx([1.6, 1.4])


def test_pue_se_acota_entre_minimo_y_maximo(supuestos):
    pue = pue_real(np.array([-1e6, 1e6]), Refrigeracion.AIRE, 1.5, supuestos)
    assert pue == pytest.approx([1.05, 2.0])


def test_el_pue_nominal_del_usuario_sustituye_al_base_y_el_clima_se_sigue_aplicando(supuestos):
    pue = pue_real(np.array([200.0]), Refrigeracion.AIRE, 1.3, supuestos)
    assert pue[0] == pytest.approx(1.4)


def test_pue_es_monotono_creciente_con_el_calor(supuestos):
    grados_dia = np.linspace(0, 3000, 31)
    for refrigeracion in Refrigeracion:
        pue = pue_real(grados_dia, refrigeracion, 1.3, supuestos)
        assert np.all(np.diff(pue) >= 0)


def test_wue_evaporativa_crece_con_el_calor_a_mano(supuestos):
    # 2,0 + 0,1 * (200 - 100) / 10 = 3,0; a la referencia o menos no baja del base
    wue = wue_real(np.array([200.0, 100.0, 0.0]), Refrigeracion.EVAPORATIVA, supuestos)
    assert wue == pytest.approx([3.0, 2.0, 2.0])


@pytest.mark.parametrize("refrigeracion", [Refrigeracion.AIRE, Refrigeracion.INMERSION])
def test_wue_de_aire_e_inmersion_es_cero(supuestos, refrigeracion):
    assert np.all(wue_real(np.array([0.0, 100.0, 4000.0]), refrigeracion, supuestos) == 0)


def test_factor_pendiente_por_tramos_con_borde_inferior_incluido(supuestos):
    factor = factor_pendiente(np.array([0.0, 4.99, 5.0, 9.99, 10.0, 50.0]), supuestos)
    assert factor == pytest.approx([1.0, 1.0, 1.1, 1.1, 1.2, 1.2])


def test_factor_pendiente_es_no_decreciente(supuestos):
    assert np.all(np.diff(factor_pendiente(np.linspace(0, 60, 200), supuestos)) >= 0)


def test_factor_sismico_por_tramos_ncse_02(supuestos):
    factor = factor_sismico(np.array([0.0, 0.039, 0.04, 0.079, 0.08, 0.25]), supuestos)
    assert factor == pytest.approx([1.0, 1.0, 1.5, 1.5, 2.0, 2.0])


def test_un_dato_ausente_da_factor_nan_y_no_el_del_ultimo_tramo(supuestos):
    assert np.isnan(factor_pendiente(np.array([np.nan]), supuestos)[0])
    assert np.isnan(factor_sismico(np.array([np.nan]), supuestos)[0])


def test_factor_emisiones_igual_al_nacional_con_la_renovable_de_referencia(supuestos):
    # r = 0,5 (referencia): 0,2 * (0,5 + 0,5 * 0,5/0,5) = 0,2
    assert factor_emisiones(np.array([0.5]), supuestos)[0] == pytest.approx(0.2)


def test_factor_emisiones_baja_con_mas_renovable_a_mano(supuestos):
    # r = 1: 0,2 * (0,5 + 0) = 0,1; r = 0: 0,2 * (0,5 + 0,5 * 1/0,5) = 0,3
    assert factor_emisiones(np.array([1.0, 0.0]), supuestos) == pytest.approx([0.1, 0.3])
