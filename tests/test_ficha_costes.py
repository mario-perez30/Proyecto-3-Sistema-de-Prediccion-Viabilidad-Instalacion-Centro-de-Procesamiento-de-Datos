"""Tests de los costes de la ficha (envoltorio de ``cpd.costes`` para un municipio)."""

from __future__ import annotations

import pandas as pd
import pytest

from cpd.costes.configuracion import PRESETS
from cpd.ficha_costes import AjustesCostes, calcular_ficha_costes, valores_de_preset
from cpd.viabilidad import ParametrosCPD

MESES_PREVISION = 120


@pytest.fixture
def indicadores() -> pd.DataFrame:
    """Un municipio con todas las columnas que piden los costes."""
    return pd.DataFrame(
        {
            "codigo_ine": ["28079"],
            "grados_dia_refrigeracion": [900.0],
            "pendiente_media_pct": [3.0],
            "sismicidad_ab_g": [0.04],
            "dist_subestacion_220kv_km": [5.0],
            "dist_subestacion_400kv_km": [15.0],
            "precio_suelo_urbano_eur_m2": [300.0],
            "salario_medio_eur": [30_000.0],
            "pct_renovable": [0.4],
            "estres_hidrico_score": [4.5],
        }
    )


@pytest.fixture
def prevision() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "mes": pd.date_range("2027-01-01", periods=MESES_PREVISION, freq="MS"),
            "prediccion": 80.0,
            "inferior": 50.0,
            "superior": 130.0,
        }
    )


def _ajustes(**cambios) -> AjustesCostes:
    base = {
        "tier": "III",
        "refrigeracion": "evaporativa",
        "terreno": "compra",
        "vida_util_anios": 10,
        "escenario_crisis": False,
    }
    return AjustesCostes(**{**base, **cambios})


def _costes(indicadores, prevision, **cambios):
    cpd = ParametrosCPD(potencia_it_mw=20.0, pue=1.3, factor_carga=0.75)
    return calcular_ficha_costes(indicadores, _ajustes(**cambios).configuracion(cpd), prevision)


def test_rangos_ordenados_y_partidas_suman_el_total(indicadores, prevision):
    costes = _costes(indicadores, prevision)

    assert costes.capex.bajo < costes.capex.central < costes.capex.alto
    assert costes.opex_anio1.bajo < costes.opex_anio1.central < costes.opex_anio1.alto
    assert sum(costes.capex_partidas.values()) == pytest.approx(costes.capex.central)
    assert sum(costes.opex_partidas.values()) == pytest.approx(costes.opex_anio1.central)
    assert costes.datos_completos


def test_serie_opex_tiene_un_punto_por_anio_de_vida_util_con_banda(indicadores, prevision):
    costes = _costes(indicadores, prevision, vida_util_anios=8)

    serie = costes.serie_opex
    assert len(serie) == 8
    assert (serie["opex_bajo"] < serie["opex_total"]).all()
    assert (serie["opex_total"] < serie["opex_alto"]).all()
    assert serie["opex_total"].iloc[0] == pytest.approx(costes.opex_anio1.central)


def test_escenario_de_crisis_encarece_los_primeros_anios(indicadores, prevision):
    normal = _costes(indicadores, prevision)
    crisis = _costes(indicadores, prevision, escenario_crisis=True)

    assert crisis.opex_anio1.central > normal.opex_anio1.central
    assert crisis.serie_opex["opex_total"].iloc[-1] == pytest.approx(
        normal.serie_opex["opex_total"].iloc[-1]
    )


def test_alquiler_quita_capex_de_suelo_y_pasa_a_opex(indicadores, prevision):
    compra = _costes(indicadores, prevision)
    alquiler = _costes(indicadores, prevision, terreno="alquiler")

    assert alquiler.capex_partidas["suelo"] == 0
    assert alquiler.opex_partidas["alquiler"] > compra.opex_partidas["alquiler"]


def test_aviso_hidrico_solo_con_refrigeracion_de_agua(indicadores, prevision):
    con_agua = _costes(indicadores, prevision, refrigeracion="evaporativa")
    con_aire = _costes(indicadores, prevision, refrigeracion="aire")

    assert any("hídrico" in a for a in con_agua.avisos)
    assert not any("hídrico" in a for a in con_aire.avisos)


def test_sin_ingreso_no_hay_roi(indicadores, prevision):
    costes = _costes(indicadores, prevision)

    assert costes.roi is None
    assert costes.payback_anios is None


def test_con_ingreso_hay_roi_y_payback(indicadores, prevision):
    costes = _costes(indicadores, prevision, ingreso_eur_kw_mes=250.0, vida_util_anios=15)

    assert costes.roi is not None
    assert costes.payback_anios is not None
    assert 0 < costes.payback_anios <= 15


def test_ingreso_muy_bajo_no_se_recupera(indicadores, prevision):
    costes = _costes(indicadores, prevision, ingreso_eur_kw_mes=1.0)

    assert costes.roi < 0
    assert costes.payback_anios is None


def test_energia_del_anio1_es_la_partida_de_la_ficha_con_su_banda(indicadores, prevision):
    costes = _costes(indicadores, prevision)

    energia = costes.energia_anio1
    assert energia.central == pytest.approx(costes.opex_partidas["energia"])
    assert energia.bajo < energia.central < energia.alto
    # La banda solo mueve la energía: la diferencia con el OPEX total es la misma
    serie = costes.serie_opex.iloc[0]
    assert energia.alto - energia.central == pytest.approx(serie["opex_alto"] - serie["opex_total"])


def test_recursos_y_dimensionamiento(indicadores, prevision):
    costes = _costes(indicadores, prevision)
    horas_ti = 20.0 * 0.75 * 8760  # potencia x carga x horas = MWh de TI

    assert costes.consumo_mwh_anio == pytest.approx(horas_ti * costes.pue_real)
    assert costes.pue_real > 1
    assert costes.agua_m3_anio > 0  # refrigeración evaporativa: consume agua
    assert costes.dimensiones.racks > 0
    assert costes.dimensiones.servidores > costes.dimensiones.racks
    assert costes.dimensiones.fte > 0


def test_exige_un_unico_municipio(indicadores, prevision):
    dos = pd.concat([indicadores, indicadores], ignore_index=True)

    with pytest.raises(ValueError, match="único municipio"):
        _costes(dos, prevision)


def test_falta_una_columna_de_indicadores_lanza_valueerror(indicadores, prevision):
    with pytest.raises(ValueError, match="pct_renovable"):
        _costes(indicadores.drop(columns="pct_renovable"), prevision)


@pytest.mark.parametrize("preset", list(PRESETS))
def test_valores_de_preset_son_tipos_simples_para_los_widgets(preset):
    valores = valores_de_preset(preset)

    assert isinstance(valores["potencia_it_mw"], float)
    assert 0 < valores["factor_carga"] <= 1
    assert valores["tier"] in {"I", "II", "III", "IV"}
    assert isinstance(valores["refrigeracion"], str)
