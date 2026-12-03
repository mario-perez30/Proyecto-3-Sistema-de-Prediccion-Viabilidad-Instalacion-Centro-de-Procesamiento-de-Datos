"""Tests del modelo de costes con casos calculados a mano (supuestos redondos de conftest)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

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


def _calcular(municipios, supuestos, prevision, cfg=None, **columnas) -> pd.DataFrame:
    return calcular_costes(municipios(**columnas), cfg or _cfg(), prevision, supuestos)


def test_capex_por_partida_a_mano(municipios, supuestos, prevision):
    r = _calcular(municipios, supuestos, prevision).iloc[0]

    assert r["capex_edificio"] == pytest.approx(100_000_000)  # 10 MW * 10 M€
    assert r["capex_conexion"] == pytest.approx(3_000_000)  # 1 M€ + 20 km * 0,1 M€
    assert r["capex_suelo"] == pytest.approx(500_000)  # 10.000 m² * 100 €/m² * 0,5
    assert r["capex_ti"] == 0
    assert r["capex_fv"] == 0
    assert r["capex_total"] == pytest.approx(103_500_000)


def test_opex_anio1_por_partida_a_mano(municipios, supuestos, prevision):
    r = _calcular(municipios, supuestos, prevision).iloc[0]

    # consumo = 10 * 0,5 * 1,5 * 1000 h = 7.500 MWh; (50 + 10 peajes) €/MWh
    assert r["opex_energia"] == pytest.approx(450_000)
    assert r["opex_agua"] == 0
    assert r["opex_personal"] == pytest.approx(900_000)  # 20 FTE * 30.000 * 1,5
    assert r["opex_mantenimiento"] == pytest.approx(2_000_000)  # 2 % de 100 M€
    assert r["opex_otros"] == pytest.approx(1_035_000)  # 1 % de 103,5 M€
    assert r["opex_alquiler"] == 0
    assert r["opex_anio1"] == pytest.approx(4_385_000)


def test_coste_total_de_la_vida_util_suma_capex_y_opex_de_cada_anio(
    municipios, supuestos, prevision
):
    r = _calcular(municipios, supuestos, prevision).iloc[0]

    # energía por año: 7.500 * (60, 70, 80) -> opex 4,385 M€, 4,460 M€, 4,535 M€
    assert r["coste_total_vida_util"] == pytest.approx(103_500_000 + 13_380_000)
    descontado = 103_500_000 + 4_385_000 / 1.1 + 4_460_000 / 1.21 + 4_535_000 / 1.331
    assert r["coste_total_vida_util_descontado"] == pytest.approx(descontado)


def test_agua_a_mano_con_refrigeracion_evaporativa(municipios, supuestos, prevision):
    cfg = _cfg(refrigeracion="evaporativa", pue=1.2)

    r = _calcular(municipios, supuestos, prevision, cfg).iloc[0]

    # WUE 2 L/kWh a la referencia: 10 MW * 0,5 * 1000 h * 2 = 10.000 m³ * 2 €/m³
    assert r["opex_agua"] == pytest.approx(20_000)
    # PUE 1,2 -> 6.000 MWh * 60 €/MWh
    assert r["opex_energia"] == pytest.approx(360_000)


def test_el_precio_del_agua_del_municipio_manda_y_si_falta_la_columna_se_usa_el_nacional(
    municipios, supuestos, prevision
):
    cfg = _cfg(refrigeracion="evaporativa", pue=1.2)
    datos = municipios(precio_agua_eur_m3=3.0)

    con_columna = calcular_costes(datos, cfg, prevision, supuestos).iloc[0]
    sin_columna = calcular_costes(
        datos.drop(columns=["precio_agua_eur_m3"]), cfg, prevision, supuestos
    ).iloc[0]

    assert con_columna["opex_agua"] == pytest.approx(30_000)
    assert sin_columna["opex_agua"] == pytest.approx(20_000)  # precio nacional redondo: 2 €/m³


def test_personal_usa_el_minimo_de_plantilla(municipios, supuestos, prevision):
    r = _calcular(municipios, supuestos, prevision, _cfg(potencia_it_mw=0.5)).iloc[0]
    assert r["opex_personal"] == pytest.approx(3 * 30_000 * 1.5)


def test_el_pue_nominal_cambia_el_consumo(municipios, supuestos, prevision):
    r = _calcular(municipios, supuestos, prevision, _cfg(pue=1.3)).iloc[0]
    assert r["pue_real"] == pytest.approx(1.3)
    assert r["opex_energia"] == pytest.approx(10 * 0.5 * 1.3 * 1000 * 60)


def test_alquiler_mueve_el_suelo_del_capex_al_opex(municipios, supuestos, prevision):
    compra = _calcular(municipios, supuestos, prevision, _cfg(terreno="compra")).iloc[0]
    alquiler = _calcular(municipios, supuestos, prevision, _cfg(terreno="alquiler")).iloc[0]

    assert alquiler["capex_suelo"] == 0
    assert alquiler["capex_total"] == pytest.approx(compra["capex_total"] - 500_000)
    assert compra["opex_alquiler"] == 0
    # 10.000 m² * 100 €/m² * 0,5 * 10 % de rentabilidad
    assert alquiler["opex_alquiler"] == pytest.approx(50_000)


def test_alquiler_sube_cada_anio_con_el_ipc(municipios, supuestos, prevision):
    serie = serie_opex(municipios(), _cfg(terreno="alquiler"), prevision, supuestos)

    assert serie["opex_alquiler"].to_numpy() == pytest.approx([50_000, 55_000, 60_500])


def test_serie_opex_en_formato_largo(municipios, supuestos, prevision):
    serie = serie_opex(municipios(n=2), _cfg(), prevision, supuestos)

    assert len(serie) == 2 * 3
    assert list(serie["anio_operacion"].unique()) == [1, 2, 3]
    assert list(serie["anio"].unique()) == [2027, 2028, 2029]
    assert serie["opex_total"].iloc[:3].to_numpy() == pytest.approx(
        [4_385_000, 4_460_000, 4_535_000]
    )
    assert set(serie["codigo_ine"]) == {"00000", "00001"}


def test_fotovoltaica_a_mano(municipios, supuestos, prevision):
    r = _calcular(municipios, supuestos, prevision, _cfg(fv_mwp=2)).iloc[0]

    # 2 MWp * 1000 h = 2.000 MWh: 7.500 * 60 - 2.000 * 50
    assert r["opex_energia"] == pytest.approx(350_000)
    assert r["capex_fv"] == pytest.approx(2_000_000)
    assert r["consumo_red_mwh_anio"] == pytest.approx(5_500)


def test_la_fotovoltaica_no_vende_mas_de_lo_que_se_consume(municipios, supuestos, prevision):
    r = _calcular(municipios, supuestos, prevision, _cfg(fv_mwp=20)).iloc[0]

    # producción 20.000 MWh se limita al consumo de 7.500 MWh: 7.500 * (60 - 50)
    assert r["opex_energia"] == pytest.approx(75_000)
    assert r["consumo_red_mwh_anio"] == 0


def test_factores_de_tier_pendiente_y_sismo_multiplican_el_edificio(
    municipios, supuestos, prevision
):
    base = _calcular(municipios, supuestos, prevision).iloc[0]["capex_edificio"]
    tier_iv = _calcular(municipios, supuestos, prevision, _cfg(tier="IV")).iloc[0]
    terreno = _calcular(
        municipios, supuestos, prevision, pendiente_media_pct=7.0, sismicidad_ab_g=0.05
    ).iloc[0]

    assert tier_iv["capex_edificio"] == pytest.approx(base * 1.5)
    assert terreno["capex_edificio"] == pytest.approx(base * 1.1 * 1.5)


def test_equipos_ti_opcionales(municipios, supuestos, prevision):
    sin = _calcular(municipios, supuestos, prevision).iloc[0]
    con = _calcular(municipios, supuestos, prevision, _cfg(incluir_equipos_ti=True)).iloc[0]

    # 1.000 racks * 5.000 + 10.000 servidores * 10.000
    assert sin["capex_ti"] == 0
    assert con["capex_ti"] == pytest.approx(105_000_000)
    assert con["capex_total"] == pytest.approx(sin["capex_total"] + 105_000_000)


def test_co2_usa_consumo_de_red_y_factor_corregido_por_renovables(municipios, supuestos, prevision):
    nacional = _calcular(municipios, supuestos, prevision).iloc[0]
    verde = _calcular(municipios, supuestos, prevision, pct_renovable=1.0).iloc[0]

    assert nacional["co2_t_anio"] == pytest.approx(7_500 * 0.2)
    assert verde["co2_t_anio"] == pytest.approx(7_500 * 0.1)


def test_el_rango_son_los_percentiles_5_y_95_de_la_simulacion(municipios, supuestos, prevision):
    from cpd.costes import incertidumbre

    datos = municipios(n=3, grados_dia_refrigeracion=[0.0, 300.0, 600.0])

    r = calcular_costes(datos, _cfg(), prevision, supuestos)
    p = incertidumbre.percentiles(datos, _cfg(), prevision, supuestos=supuestos)

    for magnitud in incertidumbre.MAGNITUDES:
        np.testing.assert_allclose(r[f"{magnitud}_bajo"], p[f"{magnitud}_p05"])
        np.testing.assert_allclose(r[f"{magnitud}_alto"], p[f"{magnitud}_p95"])


def test_sin_supuestos_inciertos_el_capex_no_tiene_rango(
    municipios, supuestos, prevision, monkeypatch
):
    from cpd.costes import incertidumbre

    monkeypatch.setattr(incertidumbre, "INCERTIDUMBRES", {})

    r = _calcular(municipios, supuestos, prevision).iloc[0]

    assert r["capex_total_bajo"] == pytest.approx(r["capex_total"])
    assert r["capex_total_alto"] == pytest.approx(r["capex_total"])
    # El OPEX conserva el rango del precio eléctrico (bandas de la previsión de Mario).
    assert r["opex_anio1_bajo"] < r["opex_anio1"] < r["opex_anio1_alto"]


def test_el_rango_esta_ordenado_en_todas_las_magnitudes(municipios, supuestos, prevision):
    generador = np.random.default_rng(1)
    datos = municipios(
        n=50,
        grados_dia_refrigeracion=generador.uniform(0, 600, 50),
        pendiente_media_pct=generador.uniform(0, 40, 50),
        dist_subestacion_220kv_km=generador.uniform(0, 100, 50),
    )

    r = calcular_costes(datos, _cfg(fv_mwp=1), prevision, supuestos)

    for magnitud in ("capex_total", "opex_anio1", "coste_total_vida_util"):
        assert (r[f"{magnitud}_bajo"] <= r[magnitud]).all()
        assert (r[magnitud] <= r[f"{magnitud}_alto"]).all()


def test_mas_megavatios_cuestan_mas(municipios, supuestos, prevision):
    chico = _calcular(municipios, supuestos, prevision, _cfg(potencia_it_mw=5)).iloc[0]
    grande = _calcular(municipios, supuestos, prevision, _cfg(potencia_it_mw=50)).iloc[0]

    for columna in ("capex_total", "opex_anio1", "coste_total_vida_util"):
        assert grande[columna] > chico[columna]


def test_mas_calor_sube_pue_y_opex_y_mas_pendiente_no_baja_el_capex(
    municipios, supuestos, prevision
):
    frio = _calcular(municipios, supuestos, prevision, grados_dia_refrigeracion=0.0).iloc[0]
    calor = _calcular(municipios, supuestos, prevision, grados_dia_refrigeracion=300.0).iloc[0]
    llano = _calcular(municipios, supuestos, prevision, pendiente_media_pct=1.0).iloc[0]
    empinado = _calcular(municipios, supuestos, prevision, pendiente_media_pct=30.0).iloc[0]

    assert calor["pue_real"] > frio["pue_real"]
    assert calor["opex_energia"] > frio["opex_energia"]
    assert empinado["capex_total"] >= llano["capex_total"]
    assert empinado["factor_pendiente"] >= llano["factor_pendiente"]


def test_roi_y_payback_a_mano(municipios, supuestos, prevision):
    # ingreso anual = 10 MW * 1.000 kW * 5.000 €/kW/mes * 12 * carga 0,5 = 300 M€
    r = _calcular(municipios, supuestos, prevision, _cfg(ingreso_eur_kw_mes=5_000)).iloc[0]

    assert r["roi"] == pytest.approx((900_000_000 - 116_880_000) / 103_500_000)
    assert r["payback_anios"] == pytest.approx(103_500_000 / (300_000_000 - 4_385_000))


def test_payback_interpola_entre_anios(municipios, supuestos, prevision):
    ingreso = 56_135_000 / 60_000  # ingreso anual de 56,135 M€
    r = _calcular(municipios, supuestos, prevision, _cfg(ingreso_eur_kw_mes=ingreso)).iloc[0]

    # netos: 51,75 M€, 51,675 M€ y 51,6 M€; tras 2 años faltan 0,075 M€
    assert r["payback_anios"] == pytest.approx(2 + 75_000 / 51_600_000)


def test_payback_es_nan_si_no_se_recupera_en_la_vida_util(municipios, supuestos, prevision):
    r = _calcular(municipios, supuestos, prevision, _cfg(ingreso_eur_kw_mes=1)).iloc[0]
    assert np.isnan(r["payback_anios"])
    assert r["roi"] < 0


def test_sin_ingreso_no_hay_columnas_de_roi(municipios, supuestos, prevision):
    resultado = _calcular(municipios, supuestos, prevision)
    assert "roi" not in resultado.columns
    assert "payback_anios" not in resultado.columns


def test_el_resultado_conserva_codigo_ine_y_orden(municipios, supuestos, prevision):
    datos = municipios(n=4)
    resultado = calcular_costes(datos, _cfg(), prevision, supuestos)
    assert list(resultado["codigo_ine"]) == list(datos["codigo_ine"])


def test_no_modifica_los_indicadores_de_entrada(municipios, supuestos, prevision):
    datos = municipios(n=3)
    copia = datos.copy()
    calcular_costes(datos, _cfg(), prevision, supuestos)
    pd.testing.assert_frame_equal(datos, copia)


def test_columna_ausente_falla_con_su_nombre(municipios, supuestos, prevision):
    datos = municipios().drop(columns=["salario_medio_eur"])
    with pytest.raises(ValueError, match="salario_medio_eur"):
        calcular_costes(datos, _cfg(), prevision, supuestos)


def test_un_municipio_sin_dato_da_nan_en_su_fila_y_no_contamina_a_los_demas(
    municipios, supuestos, prevision
):
    datos = municipios(n=3, salario_medio_eur=[30_000.0, np.nan, 30_000.0])

    r = calcular_costes(datos, _cfg(), prevision, supuestos)

    assert r["datos_completos"].tolist() == [True, False, True]
    assert np.isnan(r["opex_anio1"].iloc[1])
    assert r["opex_anio1"].iloc[[0, 2]].tolist() == pytest.approx([4_385_000, 4_385_000])
    assert r["capex_total"].notna().all()


def test_un_dato_que_no_se_usa_no_anula_el_municipio(municipios, supuestos, prevision):
    # En compra no hay alquiler y con aire no hay agua: el precio de suelo y de agua no importan
    # para el OPEX de esas partidas, y sin sobrecoste de 400 kV su distancia tampoco.
    datos = municipios(precio_agua_eur_m3=np.nan, dist_subestacion_400kv_km=np.nan)

    r = calcular_costes(datos, _cfg(), prevision, supuestos).iloc[0]

    assert r["opex_agua"] == 0
    assert r["opex_alquiler"] == 0
    assert r["opex_anio1"] == pytest.approx(4_385_000)
