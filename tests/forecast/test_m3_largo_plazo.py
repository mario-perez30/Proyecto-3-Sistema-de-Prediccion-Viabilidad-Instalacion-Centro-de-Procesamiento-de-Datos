"""Tests del anclaje a largo plazo, las bandas y el contrato de salida de M3."""

import numpy as np
import pandas as pd
import pytest
from m3_sintetica import NIVEL_BASE, serie_sintetica

from p3_planificacion_cpd.forecast import largo_plazo
from p3_planificacion_cpd.forecast.datos import agregar_mensual
from p3_planificacion_cpd.forecast.modelos import MODELOS

COLUMNAS_CONTRATO = [
    "anio",
    "precio_central_eur_mwh",
    "precio_bajo_eur_mwh",
    "precio_alto_eur_mwh",
]


@pytest.fixture
def prevision(cfg):
    """Previsión completa sobre la serie sintética: (anual, mensual, sigma, nivel)."""
    serie = serie_sintetica(meses=155, ruido=0.05)  # termina en nov 2026 como los datos reales
    indice = largo_plazo.indice_estacional(serie, largo_plazo._anios_crisis(cfg))
    nivel = largo_plazo.nivel_largo_plazo(serie, indice, cfg["largo_plazo"]["periodos_nivel"])
    modelo = MODELOS["reversion"](serie, cfg["largo_plazo"]["meses_convergencia"] + 1, cfg)
    central = largo_plazo.anclar_prevision(modelo, serie.index[-1], nivel, indice, cfg)
    sigma = largo_plazo.sigma_por_anio({1: np.full(5, 0.2), 2: np.full(5, 0.3)}, 0.45, cfg)
    anual, mensual = largo_plazo.construir_prevision(central, sigma, cfg)
    return anual, mensual, sigma, nivel


def test_contrato_columnas_y_tipos(prevision):
    anual = prevision[0]

    assert list(anual.columns) == COLUMNAS_CONTRATO
    assert pd.api.types.is_integer_dtype(anual["anio"])
    for columna in COLUMNAS_CONTRATO[1:]:
        assert pd.api.types.is_float_dtype(anual[columna])


def test_contrato_anios_consecutivos_desde_2027_durante_15_anios(prevision):
    anios = prevision[0]["anio"].tolist()

    assert anios == list(range(2027, 2042))


def test_contrato_bajo_central_alto_ordenados_y_precios_positivos(prevision):
    anual = prevision[0]

    assert (anual["precio_bajo_eur_mwh"] > 0).all()
    assert (anual["precio_bajo_eur_mwh"] <= anual["precio_central_eur_mwh"]).all()
    assert (anual["precio_central_eur_mwh"] <= anual["precio_alto_eur_mwh"]).all()
    assert anual.notna().all().all()


def test_la_banda_no_se_estrecha_con_el_horizonte(prevision):
    anual = prevision[0]
    ancho = np.log(anual["precio_alto_eur_mwh"] / anual["precio_bajo_eur_mwh"])

    assert (np.diff(ancho) >= -1e-12).all()
    assert ancho.iloc[-1] > ancho.iloc[0]


def test_el_largo_plazo_converge_al_nivel_anclado(prevision):
    anual, _, _, nivel = prevision

    assert anual["precio_central_eur_mwh"].iloc[-1] == pytest.approx(nivel, rel=1e-9)
    assert nivel == pytest.approx(NIVEL_BASE, rel=0.1)


def test_mensual_tiene_las_mismas_columnas_y_cubre_los_anios(prevision):
    _, mensual, _, _ = prevision

    assert list(mensual.columns) == ["fecha", *COLUMNAS_CONTRATO[1:]]
    assert (mensual["fecha"].dt.day == 1).all()
    assert mensual["fecha"].is_monotonic_increasing
    assert (mensual["precio_bajo_eur_mwh"] <= mensual["precio_alto_eur_mwh"]).all()


def test_peso_del_modelo_baja_linealmente_y_se_anula():
    pesos = largo_plazo.peso_modelo(np.array([0, 12, 24, 36]), 24)

    np.testing.assert_allclose(pesos, [1.0, 0.5, 0.0, 0.0])


def test_sigma_se_acota_por_la_historica_y_no_decrece(cfg):
    sigma = largo_plazo.sigma_por_anio({1: np.full(4, 2.0), 2: np.full(4, 3.0)}, 0.45, cfg)

    assert sigma.max() == pytest.approx(0.45)
    assert (np.diff(sigma) >= 0).all()
    assert len(sigma) == cfg["largo_plazo"]["anios"]


def test_sigma_exige_backtesting_del_primer_anio(cfg):
    with pytest.raises(ValueError, match="12 primeros meses"):
        largo_plazo.sigma_por_anio({}, 0.45, cfg)


def test_agregar_mensual_hace_la_media_y_descarta_meses_incompletos():
    dias = pd.date_range("2024-01-01", "2024-03-15", freq="D")
    diaria = pd.Series(np.where(dias.month == 1, 10.0, 20.0), index=dias)

    mensual = agregar_mensual(diaria, min_cobertura=0.9)

    assert list(mensual.index) == [pd.Timestamp("2024-01-01"), pd.Timestamp("2024-02-01")]
    assert mensual.tolist() == [10.0, 20.0]


def test_agregar_mensual_falla_si_hay_hueco_entre_meses():
    dias = pd.date_range("2024-01-01", "2024-01-31", freq="D").append(
        pd.date_range("2024-03-01", "2024-03-31", freq="D")
    )

    with pytest.raises(ValueError, match="intermedios"):
        agregar_mensual(pd.Series(1.0, index=dias), min_cobertura=0.9)
