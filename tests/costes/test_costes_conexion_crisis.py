"""Conexión eléctrica por potencia (red de distribución, 400 kV) y escenario de crisis."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpd.costes.avisos import AVISO_400KV, avisos_encaje
from cpd.costes.configuracion import ConfiguracionCPD
from cpd.costes.modelo import calcular_costes, serie_opex


def _cfg(**cambios: object) -> ConfiguracionCPD:
    base: dict[str, object] = dict(
        potencia_it_mw=10,
        tier="III",
        refrigeracion="aire",
        factor_carga=0.5,
        pue=1.5,
        vida_util_anios=3,
        terreno="compra",
    )
    base.update(cambios)
    return ConfiguracionCPD.crear(**base)  # type: ignore[arg-type]


def test_por_debajo_de_10_mw_la_conexion_es_fija_y_no_depende_de_la_distancia(
    municipios, supuestos, prevision
):
    datos = municipios(n=2, dist_subestacion_220kv_km=[5.0, 200.0])

    for potencia in (1, 9.99):
        r = calcular_costes(datos, _cfg(potencia_it_mw=potencia), prevision, supuestos)
        assert r["capex_conexion"].tolist() == pytest.approx([2_000_000, 2_000_000])


def test_en_10_mw_salta_a_la_subestacion_de_220_kv(municipios, supuestos, prevision):
    datos = municipios(n=2, dist_subestacion_220kv_km=[5.0, 200.0])

    r = calcular_costes(datos, _cfg(potencia_it_mw=10), prevision, supuestos)

    assert r["capex_conexion"].tolist() == pytest.approx([1_500_000, 21_000_000])  # 1 M€ + km*0,1


def test_conexion_suma_sobrecoste_si_la_potencia_es_grande_y_no_hay_400kv_cerca(
    municipios, supuestos, prevision
):
    grande = _cfg(potencia_it_mw=100)
    lejos = calcular_costes(
        municipios(dist_subestacion_400kv_km=50.0), grande, prevision, supuestos
    )
    cerca = calcular_costes(
        municipios(dist_subestacion_400kv_km=30.0), grande, prevision, supuestos
    )
    pequena = calcular_costes(
        municipios(dist_subestacion_400kv_km=50.0), _cfg(potencia_it_mw=99), prevision, supuestos
    )

    assert lejos.iloc[0]["capex_conexion"] == pytest.approx(1_000_000 + 2_000_000 + 5_000_000)
    assert cerca.iloc[0]["capex_conexion"] == pytest.approx(3_000_000)
    assert pequena.iloc[0]["capex_conexion"] == pytest.approx(3_000_000)


def test_con_potencia_grande_y_sin_dato_de_400kv_la_conexion_es_nan(
    municipios, supuestos, prevision
):
    datos = municipios(dist_subestacion_400kv_km=np.nan)

    r = calcular_costes(datos, _cfg(potencia_it_mw=100), prevision, supuestos)

    assert np.isnan(r["capex_conexion"].iloc[0])


def test_aviso_de_400_kv_desde_50_mw_y_mas_de_40_km(municipios, supuestos):
    datos = municipios(n=2, dist_subestacion_400kv_km=[40.0, 40.1])

    grande = avisos_encaje(datos, _cfg(potencia_it_mw=50), supuestos)
    pequena = avisos_encaje(datos, _cfg(potencia_it_mw=49.9), supuestos)

    assert [AVISO_400KV in a for a in grande] == [False, True]
    assert all(AVISO_400KV not in a for a in pequena)


def test_con_crisis_sube_el_opex_de_los_anios_1_y_2_y_no_los_demas(
    municipios, supuestos, prevision
):
    normal = serie_opex(municipios(), _cfg(), prevision, supuestos)
    crisis = serie_opex(municipios(), _cfg(escenario_crisis=True), prevision, supuestos)

    # energía 7.500 MWh * (200 + 10) = 1.575.000 frente a 450.000 y 525.000
    assert crisis["opex_total"].tolist() == pytest.approx([5_510_000, 5_510_000, 4_535_000])
    assert crisis["opex_total"].iloc[:2].gt(normal["opex_total"].iloc[:2]).all()
    assert crisis["opex_total"].iloc[2] == normal["opex_total"].iloc[2]


def test_la_crisis_afecta_a_los_tres_escenarios_y_al_coste_total(municipios, supuestos, prevision):
    r = calcular_costes(municipios(), _cfg(escenario_crisis=True), prevision, supuestos).iloc[0]

    sin_crisis = calcular_costes(municipios(), _cfg(), prevision, supuestos).iloc[0]

    assert r["opex_anio1"] == pytest.approx(5_510_000)
    # Los primeros años valen el precio de crisis en todas las simulaciones: sube todo el rango.
    assert r["opex_anio1_bajo"] > sin_crisis["opex_anio1_bajo"]
    assert r["opex_anio1_alto"] > sin_crisis["opex_anio1_alto"]
    assert r["coste_total_vida_util"] == pytest.approx(103_500_000 + 2 * 5_510_000 + 4_535_000)


def test_sin_crisis_el_resultado_es_el_de_siempre(municipios, supuestos, prevision):
    datos = municipios(n=3, grados_dia_refrigeracion=[0.0, 100.0, 200.0])

    por_defecto = calcular_costes(datos, _cfg(), prevision, supuestos)
    explicito = calcular_costes(datos, _cfg(escenario_crisis=False), prevision, supuestos)

    pd.testing.assert_frame_equal(por_defecto, explicito)
    assert por_defecto["opex_anio1"].iloc[1] == pytest.approx(4_385_000)
