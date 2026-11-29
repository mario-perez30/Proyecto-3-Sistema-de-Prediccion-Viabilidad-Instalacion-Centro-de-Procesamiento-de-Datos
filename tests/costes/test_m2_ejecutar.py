"""Tests del punto de entrada: tabla gold por preset, resumen serializable y validación."""

from __future__ import annotations

import json

import pandas as pd

from p3_planificacion_cpd.costes import ejecutar
from p3_planificacion_cpd.costes.parametros import ParametrosCPD


def test_calcular_preset_escribe_la_tabla_y_la_serie(tmp_path, municipios, supuestos, prevision):
    params = ParametrosCPD.desde_preset("empresa", vida_util_anios=3)

    tabla = ejecutar.calcular_preset(municipios(n=5), params, supuestos, prevision, tmp_path, "x")

    assert (tmp_path / "costes_x.parquet").is_file()
    leida = pd.read_parquet(tmp_path / "costes_x.parquet")
    assert len(leida) == 5
    assert {"capex_total", "opex_anio1", "avisos"} <= set(leida.columns)
    assert len(tabla) == 5
    serie = pd.read_parquet(tmp_path / "costes_x_serie_opex.parquet")
    assert len(serie) == 5 * len(prevision)


def test_resumen_es_serializable_y_trae_extremos(municipios, supuestos, prevision):
    datos = municipios(n=5, dist_subestacion_220kv_km=[1, 5, 10, 20, 90.0])
    datos["nombre"] = list("abcde")
    params = ParametrosCPD.desde_preset("empresa", vida_util_anios=3)
    tabla = ejecutar.calcular_preset(datos, params, supuestos, prevision, None, "x")

    resumen = ejecutar.resumir_preset(tabla, datos, params, supuestos)

    json.dumps(resumen)
    assert resumen["capex_total"]["minimo"] <= resumen["capex_total"]["mediana"]
    assert resumen["capex_total"]["mediana"] <= resumen["capex_total"]["maximo"]
    assert resumen["extremos"]["capex_minimo"]["nombre"] == "a"
    assert resumen["extremos"]["capex_maximo"]["nombre"] == "e"
    assert resumen["derivados"]["racks"] > 0


def test_dentro_de_rango_compara_en_millones_de_euros():
    assert ejecutar.dentro_de_rango(800e6, (600, 1200))
    assert not ejecutar.dentro_de_rango(1300e6, (600, 1200))


def test_efecto_crisis_compara_el_opex_del_anio_1_mediano(municipios, supuestos, prevision):
    params = ParametrosCPD.desde_preset("empresa", vida_util_anios=3)

    efecto = ejecutar.efecto_crisis(municipios(n=3), params, supuestos, prevision)

    assert efecto["opex_anio1_mediano"] < efecto["opex_anio1_crisis_mediano"]
    assert efecto["incremento_pct"] > 0
    assert efecto["precio_crisis_eur_mwh"] == supuestos.precio_plano.precio_crisis
    json.dumps(efecto)
