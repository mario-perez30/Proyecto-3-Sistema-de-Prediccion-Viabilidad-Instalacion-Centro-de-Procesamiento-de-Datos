"""Tests del backtesting de M3: sin fuga, orígenes, métricas por banda y exclusión de la crisis."""

import numpy as np
import pandas as pd
import pytest
from m3_sintetica import serie_sintetica

from p3_planificacion_cpd.forecast import backtesting
from p3_planificacion_cpd.forecast.modelos import MODELOS, fechas_futuras


def _espia(registro: list[tuple[pd.Timestamp, pd.Timestamp]]):
    """Modelo que anota (primer, último) mes de entrenamiento y repite el último valor."""

    def modelo(entrenamiento: pd.Series, horizonte: int, cfg: dict) -> pd.Series:
        registro.append((entrenamiento.index.min(), entrenamiento.index.max()))
        return pd.Series(entrenamiento.iloc[-1], index=fechas_futuras(entrenamiento, horizonte))

    return modelo


def test_el_modelo_nunca_ve_datos_desde_el_origen(serie, cfg):
    registro: list[tuple[pd.Timestamp, pd.Timestamp]] = []

    errores = backtesting.ejecutar_backtest(serie, {"espia": _espia(registro)}, cfg)

    origenes = backtesting.generar_origenes(serie.index, cfg)
    assert len(registro) == len(origenes)
    for (_, ultimo_entrenamiento), origen in zip(registro, origenes, strict=True):
        assert ultimo_entrenamiento < origen
        assert ultimo_entrenamiento == origen - pd.offsets.MonthBegin(1)
    assert (errores["fecha"] >= errores["origen"]).all()


def test_cambiar_los_datos_posteriores_al_origen_no_altera_la_prevision(serie, cfg):
    origen = pd.Timestamp("2022-01-01")
    futuro_alterado = serie.copy()
    futuro_alterado[futuro_alterado.index >= origen] *= 10.0

    for nombre in ("naive", "naive_estacional", "media", "reversion", "ets"):
        modelo = MODELOS[nombre]
        original = modelo(serie[serie.index < origen], 12, cfg)
        alterada = modelo(futuro_alterado[futuro_alterado.index < origen], 12, cfg)
        pd.testing.assert_series_equal(original, alterada)


def test_alterar_el_futuro_no_cambia_las_previsiones_del_backtest(serie, cfg):
    modelos = {"naive": MODELOS["naive"], "reversion": MODELOS["reversion"]}
    alterada = serie.copy()
    alterada[alterada.index >= "2024-01-01"] *= 5.0

    base = backtesting.ejecutar_backtest(serie, modelos, cfg)
    otra = backtesting.ejecutar_backtest(alterada, modelos, cfg)

    # Los orígenes anteriores a 2024 deben prever igual aunque lo real posterior haya cambiado.
    antes = base["origen"] < pd.Timestamp("2024-01-01")
    pd.testing.assert_series_equal(base.loc[antes, "prevision"], otra.loc[antes, "prevision"])


def test_origenes_empiezan_en_la_fecha_configurada_y_dejan_meses_reales(serie, cfg):
    origenes = backtesting.generar_origenes(serie.index, cfg)

    assert origenes[0] == pd.Timestamp(cfg["backtesting"]["origen_inicial"])
    pasos = np.diff([o.year * 12 + o.month for o in origenes])
    assert (pasos == cfg["backtesting"]["paso_origen_meses"]).all()
    minimo = cfg["backtesting"]["min_meses_reales"]
    assert all((serie.index >= o).sum() >= minimo for o in origenes)


def test_serie_demasiado_corta_no_genera_origenes(cfg):
    with pytest.raises(ValueError, match="demasiado corta"):
        backtesting.generar_origenes(serie_sintetica(meses=24).index, cfg)


def test_naive_en_serie_constante_tiene_error_cero(cfg):
    constante = pd.Series(
        50.0, index=pd.date_range("2014-01-01", periods=156, freq="MS"), name="precio_eur_mwh"
    )

    errores = backtesting.ejecutar_backtest(constante, {"naive": MODELOS["naive"]}, cfg)
    resumen = backtesting.resumir_por_banda(errores, cfg)

    assert resumen["naive"]["h1_24"]["mae"] == 0
    assert resumen["naive"]["h1_24"]["mape"] == 0


def test_horizontes_se_omiten_si_no_hay_dato_real(serie, cfg):
    errores = backtesting.ejecutar_backtest(serie, {"naive": MODELOS["naive"]}, cfg)

    assert errores["fecha"].max() == serie.index.max()
    assert errores["horizonte"].min() == 1
    assert errores["horizonte"].max() == cfg["backtesting"]["horizonte_max"]


def test_resumen_por_banda_separa_horizontes(serie, cfg):
    errores = backtesting.ejecutar_backtest(serie, {"media": MODELOS["media"]}, cfg)

    resumen = backtesting.resumir_por_banda(errores, cfg)["media"]

    assert set(resumen) == set(cfg["backtesting"]["bandas_horizonte"])
    assert resumen["h1_24"]["n"] == resumen["h1_12"]["n"] + resumen["h13_24"]["n"]


def test_excluir_crisis_quita_solo_los_meses_de_la_crisis(serie, cfg):
    errores = backtesting.ejecutar_backtest(serie, {"naive": MODELOS["naive"]}, cfg)

    sin_crisis = backtesting.excluir_crisis(errores, cfg)

    inicio, fin = pd.Timestamp(cfg["crisis"]["inicio"]), pd.Timestamp(cfg["crisis"]["fin"])
    assert not sin_crisis["fecha"].between(inicio, fin).any()
    assert len(errores) - len(sin_crisis) == errores["fecha"].between(inicio, fin).sum()


def test_el_backtest_penaliza_a_un_modelo_peor(serie, cfg):
    errores = backtesting.ejecutar_backtest(
        serie, {"naive_estacional": MODELOS["naive_estacional"], "naive": MODELOS["naive"]}, cfg
    )

    resumen = backtesting.resumir_por_banda(errores, cfg)

    # En una serie estacional casi sin ruido, repetir el año anterior supera a repetir el último.
    assert resumen["naive_estacional"]["h1_24"]["mae"] < resumen["naive"]["h1_24"]["mae"]


def test_errores_log_anuales_solo_cuentan_bloques_de_12_meses(serie, cfg):
    errores = backtesting.ejecutar_backtest(serie, {"media": MODELOS["media"]}, cfg)

    anuales = backtesting.errores_log_anuales(errores, "media")

    assert set(anuales) <= {1, 2}
    assert len(anuales[1]) >= len(anuales[2])
    assert np.isfinite(anuales[1]).all()
