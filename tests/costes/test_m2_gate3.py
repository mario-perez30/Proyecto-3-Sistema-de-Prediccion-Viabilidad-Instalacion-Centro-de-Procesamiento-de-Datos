"""Ajustes del Gate 3: conexión por potencia (D174) y escenario de crisis (D175)."""

from __future__ import annotations

import pandas as pd
import pytest

from p3_planificacion_cpd.costes.avisos import AVISO_400KV, avisos_encaje
from p3_planificacion_cpd.costes.modelo import calcular_costes, serie_opex
from p3_planificacion_cpd.costes.parametros import ParametrosCPD
from p3_planificacion_cpd.costes.prevision import precios_por_escenario


def _params(**cambios: object) -> ParametrosCPD:
    base: dict[str, object] = dict(
        potencia_it_mw=10,
        tier="III",
        refrigeracion="aire",
        uso=0.5,
        vida_util_anios=3,
        terreno="compra",
    )
    base.update(cambios)
    return ParametrosCPD(**base)  # type: ignore[arg-type]


def test_por_debajo_de_10_mw_la_conexion_es_fija_y_no_depende_de_la_distancia(
    municipios, supuestos, prevision
):
    datos = municipios(n=2, dist_subestacion_220kv_km=[5.0, 200.0])

    for potencia in (1, 9.99):
        r = calcular_costes(datos, _params(potencia_it_mw=potencia), supuestos, prevision)
        assert r["capex_conexion"].tolist() == pytest.approx([2_000_000, 2_000_000])


def test_en_10_mw_salta_a_la_subestacion_de_220_kv(municipios, supuestos, prevision):
    datos = municipios(n=2, dist_subestacion_220kv_km=[5.0, 200.0])

    r = calcular_costes(datos, _params(potencia_it_mw=10), supuestos, prevision)

    # 1 M€ de posición + km * 0,1 M€
    assert r["capex_conexion"].tolist() == pytest.approx([1_500_000, 21_000_000])


def test_aviso_de_400_kv_desde_50_mw_y_mas_de_40_km(municipios, supuestos):
    datos = municipios(n=2, dist_subestacion_400kv_km=[40.0, 40.1])

    grande = avisos_encaje(datos, _params(potencia_it_mw=50), supuestos)
    pequena = avisos_encaje(datos, _params(potencia_it_mw=49.9), supuestos)

    assert [AVISO_400KV in a for a in grande] == [False, True]
    assert all(AVISO_400KV not in a for a in pequena)


def test_precios_de_crisis_sustituyen_solo_los_primeros_anios(prevision):
    precios = precios_por_escenario(prevision, 3, precio_crisis=200.0, anios_crisis=2)

    for escenario in ("bajo", "central", "alto"):
        assert precios[escenario][:2].tolist() == [200.0, 200.0]
    assert precios["central"][2] == 70
    assert precios["bajo"][2] == 60
    assert precios["alto"][2] == 80


def test_la_crisis_dura_como_mucho_la_vida_util(prevision):
    precios = precios_por_escenario(prevision, 1, precio_crisis=200.0, anios_crisis=2)
    assert precios["central"].tolist() == [200.0]


def test_con_crisis_sube_el_opex_de_los_anios_1_y_2_y_no_los_demas(
    municipios, supuestos, prevision
):
    normal = serie_opex(municipios(), _params(), supuestos, prevision)
    crisis = serie_opex(municipios(), _params(escenario_crisis=True), supuestos, prevision)

    # energía 7.500 MWh * (200 + 10) = 1.575.000 frente a 450.000 y 525.000
    assert crisis["opex_total"].tolist() == pytest.approx([5_510_000, 5_510_000, 4_535_000])
    assert crisis["opex_total"].iloc[:2].gt(normal["opex_total"].iloc[:2]).all()
    assert crisis["opex_total"].iloc[2] == normal["opex_total"].iloc[2]


def test_la_crisis_afecta_a_los_tres_escenarios_y_al_coste_total(municipios, supuestos, prevision):
    r = calcular_costes(municipios(), _params(escenario_crisis=True), supuestos, prevision).iloc[0]

    assert r["opex_anio1"] == pytest.approx(5_510_000)
    assert r["opex_anio1_bajo"] == pytest.approx(1_575_000 + 900_000 + 1_600_000 + 835_000)
    assert r["opex_anio1_alto"] == pytest.approx(1_575_000 + 900_000 + 3_000_000 + 1_535_000)
    assert r["coste_total_vida_util"] == pytest.approx(103_500_000 + 2 * 5_510_000 + 4_535_000)


def test_sin_crisis_el_resultado_es_el_de_siempre(municipios, supuestos, prevision):
    datos = municipios(n=3, temp_media_anual=[8.0, 15.0, 22.0])

    por_defecto = calcular_costes(datos, _params(), supuestos, prevision)
    explicito = calcular_costes(datos, _params(escenario_crisis=False), supuestos, prevision)

    pd.testing.assert_frame_equal(por_defecto, explicito)
    assert por_defecto["opex_anio1"].iloc[1] == pytest.approx(4_385_000)
