"""Tests de la lectura de la previsión mensual de Mario y su paso a precios anuales."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpd import config
from cpd.costes.prevision import (
    anios_de_la_serie,
    cargar_prevision,
    precios_por_escenario,
    ruta_prevision_por_defecto,
)


def test_lee_el_csv_de_mario_y_convierte_mes_a_fecha(tmp_path, prevision):
    ruta = tmp_path / "prevision_mensual.csv"
    prevision.to_csv(ruta, index=False)

    leida = cargar_prevision(ruta)

    pd.testing.assert_frame_equal(leida, prevision, check_freq=False)


def test_si_falta_el_fichero_falla_con_su_ruta(tmp_path):
    with pytest.raises(FileNotFoundError, match="no_existe"):
        cargar_prevision(tmp_path / "no_existe.csv")


def test_columnas_ausentes_fallan_con_su_nombre(tmp_path, prevision):
    ruta = tmp_path / "mala.csv"
    prevision.drop(columns=["superior"]).to_csv(ruta, index=False)

    with pytest.raises(ValueError, match="superior"):
        cargar_prevision(ruta)


def test_la_ruta_por_defecto_es_la_prevision_versionada_de_mario():
    assert ruta_prevision_por_defecto() == config.MODELS_DIR / "precio" / "prevision_mensual.csv"


def test_la_prevision_real_cubre_diez_anios_completos_si_existe():
    ruta = ruta_prevision_por_defecto()
    if not ruta.is_file():
        pytest.skip("la previsión de Mario no está en este árbol")
    precios = precios_por_escenario(cargar_prevision(ruta), 10)
    assert len(precios["central"]) == 10
    assert np.all(precios["bajo"] <= precios["central"])
    assert np.all(precios["central"] <= precios["alto"])


def test_los_escenarios_son_prediccion_inferior_y_superior_en_bloques_de_12_meses(prevision):
    precios = precios_por_escenario(prevision, 3)

    assert precios["central"] == pytest.approx([50, 60, 70])
    assert precios["bajo"] == pytest.approx([40, 50, 60])
    assert precios["alto"] == pytest.approx([60, 70, 80])


def test_el_precio_anual_es_la_media_de_sus_12_meses():
    meses = pd.date_range("2026-11-01", periods=24, freq="MS")
    valores = np.concatenate([np.arange(12.0), np.full(12, 100.0)])
    tabla = pd.DataFrame(
        {"mes": meses, "prediccion": valores, "inferior": valores - 1, "superior": valores + 1}
    )

    precios = precios_por_escenario(tabla, 2)

    assert precios["central"] == pytest.approx([5.5, 100.0])  # media de 0..11 = 5,5


def test_los_meses_de_un_ultimo_anio_incompleto_se_ignoran(prevision):
    recortada = prevision.iloc[:30]  # 2 años completos y 6 meses sueltos
    assert precios_por_escenario(recortada, 2)["central"] == pytest.approx([50, 60])
    assert precios_por_escenario(recortada, 3)["central"] == pytest.approx([50, 60, 60])


def test_la_prevision_desordenada_se_ordena_por_mes(prevision):
    precios = precios_por_escenario(prevision.iloc[::-1], 3)
    assert precios["central"] == pytest.approx([50, 60, 70])


def test_si_la_vida_util_supera_la_prevision_se_mantiene_el_ultimo_nivel_anual(prevision):
    assert precios_por_escenario(prevision, 5)["central"] == pytest.approx([50, 60, 70, 70, 70])


def test_si_la_vida_util_es_menor_se_recorta(prevision):
    assert len(precios_por_escenario(prevision, 2)["central"]) == 2


def test_una_prevision_sin_un_anio_completo_falla(prevision):
    with pytest.raises(ValueError, match="12 meses"):
        precios_por_escenario(prevision.iloc[:11], 3)


def test_precios_de_crisis_sustituyen_solo_los_primeros_anios_en_los_tres_escenarios(prevision):
    precios = precios_por_escenario(prevision, 3, precio_crisis=200.0, anios_crisis=2)

    for escenario in ("bajo", "central", "alto"):
        assert precios[escenario][:2].tolist() == [200.0, 200.0]
    assert precios["central"][2] == 70
    assert precios["bajo"][2] == 60
    assert precios["alto"][2] == 80


def test_la_crisis_dura_como_mucho_la_vida_util(prevision):
    precios = precios_por_escenario(prevision, 1, precio_crisis=200.0, anios_crisis=2)
    assert precios["central"].tolist() == [200.0]


def test_los_anios_de_la_serie_arrancan_en_el_primer_mes_de_la_prevision(prevision):
    assert anios_de_la_serie(prevision, 4).tolist() == [2027, 2028, 2029, 2030]
