"""Tests de los ajustes por municipio: PUE, WUE, pendiente, sismicidad y emisiones."""

from __future__ import annotations

import numpy as np
import pytest

from p3_planificacion_cpd.costes.ajustes import (
    factor_emisiones,
    factor_pendiente,
    factor_sismico,
    pue_real,
    wue_real,
)
from p3_planificacion_cpd.enums import Refrigeracion


def test_pue_a_la_temperatura_de_referencia_es_el_base(supuestos):
    pue = pue_real(np.array([15.0]), Refrigeracion.AIRE, supuestos)
    assert pue[0] == pytest.approx(1.5)


def test_pue_sube_con_la_temperatura_a_mano(supuestos):
    # aire: 1,5 + 0,01 * (25 - 15) = 1,6; a 5 °C: 1,5 - 0,1 = 1,4
    pue = pue_real(np.array([25.0, 5.0]), Refrigeracion.AIRE, supuestos)
    assert pue == pytest.approx([1.6, 1.4])


def test_pue_se_acota_entre_minimo_y_maximo(supuestos):
    pue = pue_real(np.array([-100.0, 500.0]), Refrigeracion.AIRE, supuestos)
    assert pue == pytest.approx([1.05, 2.0])


def test_pue_objetivo_sustituye_al_base_de_la_refrigeracion(supuestos):
    # base 1,3 a 15 °C; a 25 °C: 1,3 + 0,1 = 1,4
    pue = pue_real(np.array([25.0]), Refrigeracion.AIRE, supuestos, pue_objetivo=1.3)
    assert pue[0] == pytest.approx(1.4)


def test_pue_es_monotono_creciente_con_el_calor(supuestos):
    temperaturas = np.linspace(0, 30, 31)
    for refrigeracion in Refrigeracion:
        pue = pue_real(temperaturas, refrigeracion, supuestos)
        assert np.all(np.diff(pue) >= 0)


def test_wue_evaporativa_crece_con_la_temperatura_a_mano(supuestos):
    # 2,0 + 0,1 * (25 - 15) = 3,0; a 15 °C o menos no baja del base
    wue = wue_real(np.array([25.0, 15.0, 0.0]), Refrigeracion.EVAPORATIVA, supuestos)
    assert wue == pytest.approx([3.0, 2.0, 2.0])


@pytest.mark.parametrize("refrigeracion", [Refrigeracion.AIRE, Refrigeracion.INMERSION])
def test_wue_de_aire_e_inmersion_es_cero(supuestos, refrigeracion):
    wue = wue_real(np.array([0.0, 15.0, 40.0]), refrigeracion, supuestos)
    assert np.all(wue == 0)


def test_factor_pendiente_por_tramos_con_borde_inferior_incluido(supuestos):
    # tramos: [0,5) 1,0; [5,10) 1,1; >= 10 1,2
    factor = factor_pendiente(np.array([0.0, 4.99, 5.0, 9.99, 10.0, 50.0]), supuestos)
    assert factor == pytest.approx([1.0, 1.0, 1.1, 1.1, 1.2, 1.2])


def test_factor_pendiente_es_no_decreciente(supuestos):
    factor = factor_pendiente(np.linspace(0, 60, 200), supuestos)
    assert np.all(np.diff(factor) >= 0)


def test_factor_sismico_por_tramos_ncse_02(supuestos):
    # [0, 0,04) 1,0; [0,04, 0,08) 1,5; >= 0,08 2,0
    factor = factor_sismico(np.array([0.0, 0.039, 0.04, 0.079, 0.08, 0.25]), supuestos)
    assert factor == pytest.approx([1.0, 1.0, 1.5, 1.5, 2.0, 2.0])


def test_factor_emisiones_igual_al_nacional_con_la_renovable_de_referencia(supuestos):
    # pct = 50 (referencia): 0,2 * (0,5 + 0,5 * 0,5/0,5) = 0,2
    assert factor_emisiones(np.array([50.0]), supuestos)[0] == pytest.approx(0.2)


def test_factor_emisiones_baja_con_mas_renovable_a_mano(supuestos):
    # pct = 100: 0,2 * (0,5 + 0,5 * 0/0,5) = 0,1; pct = 0: 0,2 * (0,5 + 0,5 * 1/0,5) = 0,3
    factor = factor_emisiones(np.array([100.0, 0.0]), supuestos)
    assert factor == pytest.approx([0.1, 0.3])
