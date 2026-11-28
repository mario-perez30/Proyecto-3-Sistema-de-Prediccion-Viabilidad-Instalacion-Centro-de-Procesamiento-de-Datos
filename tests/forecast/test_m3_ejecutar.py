"""Tests de la elección del modelo y del fichero gold que consume M2 (si ya se generó)."""

import json

import pandas as pd
import pytest

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.forecast.ejecutar import DIR_METRICAS, elegir_modelo

COLUMNAS_CONTRATO = [
    "anio",
    "precio_central_eur_mwh",
    "precio_bajo_eur_mwh",
    "precio_alto_eur_mwh",
]


def _resumen(mae_mape: dict[str, tuple[float, float]], banda: str) -> dict:
    return {m: {banda: {"mae": a, "mape": b}} for m, (a, b) in mae_mape.items()}


def test_elegir_modelo_toma_el_candidato_de_menor_mae_y_comprueba_el_mape(cfg):
    banda = cfg["seleccion"]["banda_criterio"]
    resumen = _resumen(
        {
            "ets": (80.0, 110.0),
            "sarima": (43.0, 54.0),
            "reversion": (42.0, 50.0),
            "media": (43.0, 54.0),
            "naive": (54.0, 78.0),
            "naive_estacional": (60.0, 90.0),
        },
        banda,
    )

    seleccion = elegir_modelo(resumen, cfg)

    assert seleccion["elegido"] == "reversion"
    assert seleccion["cumple_criterio"] is True


def test_elegir_modelo_avisa_si_no_mejora_al_naive(cfg):
    banda = cfg["seleccion"]["banda_criterio"]
    resumen = _resumen(
        {
            "ets": (80.0, 110.0),
            "sarima": (43.0, 90.0),
            "reversion": (42.0, 95.0),
            "media": (43.0, 54.0),
            "naive": (54.0, 78.0),
            "naive_estacional": (60.0, 90.0),
        },
        banda,
    )

    assert elegir_modelo(resumen, cfg)["cumple_criterio"] is False


def test_gold_generado_cumple_el_contrato_de_m2(cfg):
    ruta = rutas.GOLD / cfg["salidas"]["gold_anual"]
    if not ruta.is_file():
        pytest.skip("Falta ejecutar `python -m p3_planificacion_cpd.forecast`")

    anual = pd.read_parquet(ruta)

    assert list(anual.columns) == COLUMNAS_CONTRATO
    assert anual["anio"].tolist() == list(range(2027, 2042))
    assert (anual["precio_bajo_eur_mwh"] > 0).all()
    assert (anual["precio_bajo_eur_mwh"] <= anual["precio_central_eur_mwh"]).all()
    assert (anual["precio_central_eur_mwh"] <= anual["precio_alto_eur_mwh"]).all()


def test_metricas_generadas_son_coherentes_con_la_seleccion(cfg):
    ruta = DIR_METRICAS / cfg["salidas"]["metricas"]
    if not ruta.is_file():
        pytest.skip("Falta ejecutar `python -m p3_planificacion_cpd.forecast`")

    metricas = json.loads(ruta.read_text(encoding="utf-8"))

    assert metricas["seleccion"]["elegido"] in cfg["seleccion"]["candidatos"]
    assert metricas["seleccion"]["cumple_criterio"] == (
        metricas["seleccion"]["mape_elegido"] < metricas["seleccion"]["mape_referencia"]
    )
