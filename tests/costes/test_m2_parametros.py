"""Tests de los parámetros del CPD, los derivados y la carga de supuestos."""

from __future__ import annotations

import dataclasses

import pytest

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.costes.parametros import (
    ParametrosCPD,
    cargar_supuestos,
    derivar,
    supuestos_desde_dict,
)
from p3_planificacion_cpd.enums import PresetTamano, Refrigeracion, Terreno, Tier


def _params(**cambios: object) -> ParametrosCPD:
    base: dict[str, object] = dict(
        potencia_it_mw=10,
        tier=Tier.III,
        refrigeracion=Refrigeracion.AIRE,
        uso=0.5,
        vida_util_anios=3,
        terreno=Terreno.COMPRA,
    )
    base.update(cambios)
    return ParametrosCPD(**base)  # type: ignore[arg-type]


def test_los_parametros_son_inmutables():
    params = _params()
    with pytest.raises(dataclasses.FrozenInstanceError):
        params.uso = 0.9  # type: ignore[misc]


def test_los_textos_se_convierten_a_enumeraciones():
    params = _params(tier="IV", refrigeracion="inmersion", terreno="alquiler")
    assert params.tier is Tier.IV
    assert params.refrigeracion is Refrigeracion.INMERSION
    assert params.terreno is Terreno.ALQUILER


@pytest.mark.parametrize(
    "cambio",
    [
        {"potencia_it_mw": 0},
        {"potencia_it_mw": -1},
        {"uso": 0},
        {"uso": 1.01},
        {"vida_util_anios": 0},
        {"fv_mwp": -1},
        {"pue_objetivo": 0.9},
        {"ingreso_eur_kw_mes": -5},
    ],
)
def test_los_parametros_fuera_de_rango_se_rechazan(cambio):
    with pytest.raises(ValueError):
        _params(**cambio)


@pytest.mark.parametrize("preset", list(PresetTamano))
def test_desde_preset_lee_config_presets(preset):
    esperado = cargar_yaml("presets")[preset.value]

    params = ParametrosCPD.desde_preset(preset)

    assert params.potencia_it_mw == esperado["potencia_it_mw"]
    assert params.tier is Tier(esperado["tier"])
    assert params.refrigeracion is Refrigeracion(esperado["refrigeracion"])
    assert params.uso == esperado["uso"]
    assert params.vida_util_anios == esperado["vida_util_anios"]
    assert params.terreno is Terreno.COMPRA


def test_desde_preset_admite_texto_y_cambios():
    params = ParametrosCPD.desde_preset("hyperscale", terreno="alquiler", fv_mwp=5)
    assert params.potencia_it_mw == 100
    assert params.terreno is Terreno.ALQUILER
    assert params.fv_mwp == 5


def test_desde_preset_desconocido_falla_con_mensaje_claro():
    with pytest.raises(ValueError, match="preset"):
        ParametrosCPD.desde_preset("gigante")


def test_derivados_con_ratios_calculados_a_mano(supuestos):
    # 10 MW, aire: 10 kW/rack -> 1.000 racks; 10 servidores/rack -> 10.000; FTE max(3, 2*10) = 20
    derivados = derivar(_params(), supuestos)

    assert derivados.parcela_m2 == 10_000
    assert derivados.edificio_m2 == 5_000
    assert derivados.racks == 1_000
    assert derivados.servidores == 10_000
    assert derivados.fte == 20


def test_la_plantilla_respeta_el_minimo(supuestos):
    # 0,5 MW * 2 FTE/MW = 1 < mínimo 3
    assert derivar(_params(potencia_it_mw=0.5), supuestos).fte == 3


def test_los_racks_se_redondean_hacia_arriba(supuestos):
    # 0,25 MW = 250 kW / 10 kW = 25 racks; 0,26 MW = 260 / 10 = 26; 0,255 -> 25,5 -> 26
    assert derivar(_params(potencia_it_mw=0.255), supuestos).racks == 26


def test_la_densidad_de_rack_depende_de_la_refrigeracion(supuestos):
    inmersion = derivar(_params(refrigeracion="inmersion"), supuestos)
    assert inmersion.racks == 200  # 10.000 kW / 50 kW


def test_supuestos_con_clave_ausente_fallan_con_su_nombre(config_cruda):
    cfg = config_cruda
    del cfg["capex"]["coste_mw_base_eur"]
    with pytest.raises(ValueError, match="coste_mw_base_eur"):
        supuestos_desde_dict(cfg)


def test_tramos_decrecientes_se_rechazan(config_cruda):
    cfg = config_cruda
    cfg["capex"]["factor_pendiente"] = {"valor": {"desde": [0, 10, 5], "factor": [1, 1, 1]}}
    with pytest.raises(ValueError, match="creciente"):
        supuestos_desde_dict(cfg)


def test_la_config_real_carga_y_cada_supuesto_trae_fuente_anio_y_marca():
    supuestos = cargar_supuestos()
    assert supuestos.horas_anio == 8760

    cfg = cargar_yaml("costes")
    for seccion, contenido in cfg.items():
        if seccion == "salida":
            continue
        for clave, entrada in contenido.items():
            assert {"valor", "unidad", "fuente", "anio", "aproximado"} <= set(entrada), (
                f"{seccion}.{clave}"
            )
            assert isinstance(entrada["aproximado"], bool), f"{seccion}.{clave}"
