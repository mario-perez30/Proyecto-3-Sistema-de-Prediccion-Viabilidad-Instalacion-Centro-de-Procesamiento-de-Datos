"""Tests de los modelos de M3 y de las métricas, sobre series sintéticas de resultado conocido."""

import numpy as np
import pandas as pd
import pytest
from m3_sintetica import AMPLITUD_ESTACIONAL, NIVEL_BASE, serie_sintetica

from p3_planificacion_cpd.forecast import metricas
from p3_planificacion_cpd.forecast.largo_plazo import indice_estacional
from p3_planificacion_cpd.forecast.modelos import (
    MODELOS,
    aic_sarima_candidatas,
    ajustar_reversion,
    fechas_futuras,
)


def test_mae_rmse_mape_con_valores_calculados_a_mano():
    real = np.array([100.0, 200.0])
    prevision = np.array([110.0, 180.0])

    assert metricas.mae(real, prevision) == pytest.approx(15.0)
    assert metricas.rmse(real, prevision) == pytest.approx(np.sqrt(250.0))
    assert metricas.mape(real, prevision) == pytest.approx(10.0)


def test_metricas_son_cero_si_la_prevision_es_perfecta():
    real = np.array([5.0, 7.0, 9.0])

    assert metricas.mae(real, real) == 0
    assert metricas.rmse(real, real) == 0
    assert metricas.mape(real, real) == 0


def test_mape_rechaza_reales_no_positivos():
    with pytest.raises(ValueError, match="positivos"):
        metricas.mape(np.array([0.0, 1.0]), np.array([1.0, 1.0]))


def test_metricas_rechazan_longitudes_distintas():
    with pytest.raises(ValueError, match="Longitudes"):
        metricas.mae(np.array([1.0, 2.0]), np.array([1.0]))


def test_fechas_futuras_empiezan_el_mes_siguiente(serie):
    fechas = fechas_futuras(serie, 3)

    assert fechas[0] == serie.index[-1] + pd.offsets.MonthBegin(1)
    assert len(fechas) == 3


def test_naive_repite_el_ultimo_valor_y_la_media_es_la_historica(serie, cfg):
    naive = MODELOS["naive"](serie, 6, cfg)
    media = MODELOS["media"](serie, 6, cfg)

    assert (naive == serie.iloc[-1]).all()
    np.testing.assert_allclose(media.to_numpy(), serie.mean())


def test_naive_estacional_repite_el_ano_anterior(serie, cfg):
    prevision = MODELOS["naive_estacional"](serie, 14, cfg)

    ultimo_anio = serie.iloc[-12:].to_numpy()
    np.testing.assert_allclose(prevision.iloc[:12].to_numpy(), ultimo_anio)
    np.testing.assert_allclose(prevision.iloc[12:].to_numpy(), ultimo_anio[:2])


def test_naive_estacional_exige_un_ano_de_datos(cfg):
    with pytest.raises(ValueError, match="12 meses"):
        MODELOS["naive_estacional"](serie_sintetica(meses=6), 3, cfg)


def test_indice_estacional_detecta_la_estacionalidad_sintetica():
    serie = serie_sintetica(ruido=0.0)

    indice = indice_estacional(serie, anios_excluidos=set())

    assert indice.mean() == pytest.approx(1.0)
    # El máximo del seno está en abril (mes 4) y el mínimo en octubre (mes 10).
    assert indice.idxmax() == 4
    assert indice.idxmin() == 10
    assert indice.max() / indice.min() == pytest.approx(np.exp(2 * AMPLITUD_ESTACIONAL), rel=0.02)


def test_indice_estacional_ignora_los_anios_excluidos():
    serie = serie_sintetica(ruido=0.0)
    serie[serie.index.year == 2020] *= 50.0  # un año con nivel roto no debe cambiar la forma

    limpio = indice_estacional(serie, anios_excluidos={2020})

    assert limpio.idxmax() == 4


@pytest.mark.parametrize("nombre", ["ets", "sarima", "reversion"])
def test_modelos_con_estacionalidad_captan_el_patron_y_dan_precios_positivos(serie, cfg, nombre):
    entrenamiento = serie.iloc[:-24]
    real = serie.iloc[-24:]

    prevision = MODELOS[nombre](entrenamiento, 24, cfg)

    assert (prevision.index == real.index).all()
    assert (prevision > 0).all()
    error = metricas.mape(real.to_numpy(), prevision.to_numpy())
    error_media = metricas.mape(
        real.to_numpy(), MODELOS["media"](entrenamiento, 24, cfg).to_numpy()
    )
    assert error < error_media  # con estacionalidad clara supera a la media sin estacionalidad


def test_reversion_recupera_el_nivel_y_phi_en_un_ar1_conocido(cfg):
    rng = np.random.default_rng(1)
    meses, phi_real, mu = 600, 0.8, np.log(NIVEL_BASE)
    x = np.zeros(meses)
    for t in range(1, meses):
        x[t] = phi_real * x[t - 1] + rng.normal(0, 0.1)
    serie = pd.Series(np.exp(mu + x), index=pd.date_range("1970-01-01", periods=meses, freq="MS"))

    ajuste = ajustar_reversion(serie, cfg["modelos"]["reversion"]["phi_max"])

    assert ajuste["phi"] == pytest.approx(phi_real, abs=0.08)
    assert ajuste["mu"] == pytest.approx(mu, abs=0.1)


def test_reversion_converge_al_nivel_en_horizontes_largos(serie, cfg):
    perturbada = serie.copy()
    perturbada.iloc[-3:] *= 3.0

    prevision = MODELOS["reversion"](perturbada, 120, cfg)

    assert prevision.iloc[0] > serie.iloc[-1]
    media_ultimo_anio = prevision.iloc[-12:].mean()
    assert media_ultimo_anio == pytest.approx(NIVEL_BASE, rel=0.15)


def test_modelos_en_log_rechazan_precios_no_positivos(serie, cfg):
    con_cero = serie.copy()
    con_cero.iloc[5] = 0.0

    for nombre in ("ets", "sarima", "reversion"):
        with pytest.raises(ValueError, match="> 0"):
            MODELOS[nombre](con_cero, 3, cfg)


def test_aic_de_candidatas_va_ordenado_de_menor_a_mayor(serie, cfg):
    filas = aic_sarima_candidatas(serie.iloc[:72], cfg)

    aics = [fila["aic"] for fila in filas]
    assert aics == sorted(aics)
    assert len(filas) == len(cfg["modelos"]["sarima"]["candidatas"])


def test_modelos_son_deterministas(serie, cfg):
    primera = MODELOS["sarima"](serie, 12, cfg)
    segunda = MODELOS["sarima"](serie, 12, cfg)

    pd.testing.assert_series_equal(primera, segunda)
