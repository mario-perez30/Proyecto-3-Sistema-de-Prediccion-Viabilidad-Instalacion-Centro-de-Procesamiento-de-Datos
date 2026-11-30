"""Tests de la configuración del CPD (reutiliza ParametrosCPD de Mario) y los derivados."""

from __future__ import annotations

import dataclasses

import pytest

from cpd.costes.configuracion import PRESETS, ConfiguracionCPD, derivar
from cpd.costes.supuestos import SUPUESTOS
from cpd.costes.tipos import PresetTamano, Refrigeracion, Terreno, Tier
from cpd.viabilidad import ParametrosCPD


def _cfg(**cambios: object) -> ConfiguracionCPD:
    base: dict[str, object] = dict(
        potencia_it_mw=10, tier="III", refrigeracion="aire", factor_carga=0.5, pue=1.5
    )
    base.update(cambios)
    return ConfiguracionCPD.crear(**base)  # type: ignore[arg-type]


def test_la_configuracion_contiene_los_parametros_de_mario_sin_duplicarlos():
    cfg = _cfg()

    assert isinstance(cfg.cpd, ParametrosCPD)
    assert (cfg.potencia_it_mw, cfg.pue, cfg.factor_carga) == (10, 1.5, 0.5)
    nombres = {f.name for f in dataclasses.fields(ConfiguracionCPD)}
    assert not nombres & {"potencia_it_mw", "pue", "factor_carga", "uso"}


def test_la_configuracion_es_inmutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        _cfg().tier = Tier.IV  # type: ignore[misc]


def test_los_textos_se_convierten_a_enumeraciones():
    cfg = _cfg(tier="IV", refrigeracion="inmersion", terreno="alquiler")
    assert cfg.tier is Tier.IV
    assert cfg.refrigeracion is Refrigeracion.INMERSION
    assert cfg.terreno is Terreno.ALQUILER


def test_sin_pue_se_usa_el_nominal_de_la_refrigeracion():
    cfg = ConfiguracionCPD.crear(potencia_it_mw=10, tier="III", refrigeracion="evaporativa")
    assert cfg.pue == SUPUESTOS.tipos_refrigeracion[Refrigeracion.EVAPORATIVA].pue_base


@pytest.mark.parametrize(
    "cambio",
    [
        {"potencia_it_mw": 0},
        {"potencia_it_mw": -1},
        {"factor_carga": 0},
        {"factor_carga": 1.01},
        {"vida_util_anios": 0},
        {"fv_mwp": -1},
        {"pue": 0.9},
        {"ingreso_eur_kw_mes": -5},
    ],
)
def test_los_parametros_fuera_de_rango_se_rechazan(cambio):
    with pytest.raises(ValueError):
        _cfg(**cambio)


def test_con_cambia_un_campo_propio_o_de_los_parametros_de_mario_sin_tocar_el_original():
    original = _cfg()

    nueva = original.con(potencia_it_mw=20, tier="IV")

    assert (nueva.potencia_it_mw, nueva.tier) == (20, Tier.IV)
    assert (original.potencia_it_mw, original.tier) == (10, Tier.III)


@pytest.mark.parametrize("preset", list(PresetTamano))
def test_los_presets_son_validos_y_usan_el_pue_nominal(preset):
    cfg = ConfiguracionCPD.desde_preset(preset)

    assert cfg.terreno is Terreno.COMPRA
    assert cfg.pue == SUPUESTOS.tipos_refrigeracion[cfg.refrigeracion].pue_base
    assert PRESETS[preset]["potencia_it_mw"] == cfg.potencia_it_mw


def test_desde_preset_admite_texto_y_cambios():
    cfg = ConfiguracionCPD.desde_preset("hyperscale", terreno="alquiler", fv_mwp=5)
    assert cfg.potencia_it_mw == 100
    assert cfg.terreno is Terreno.ALQUILER
    assert cfg.fv_mwp == 5


def test_desde_preset_desconocido_falla_con_mensaje_claro():
    with pytest.raises(ValueError, match="preset"):
        ConfiguracionCPD.desde_preset("gigante")


def test_derivados_con_ratios_calculados_a_mano(supuestos):
    # 10 MW, aire: 10 kW/rack -> 1.000 racks; 10 servidores/rack -> 10.000; FTE max(3, 2*10) = 20
    derivados = derivar(_cfg(), supuestos)

    assert derivados.parcela_m2 == 10_000
    assert derivados.edificio_m2 == 5_000
    assert derivados.racks == 1_000
    assert derivados.servidores == 10_000
    assert derivados.fte == 20


def test_la_plantilla_respeta_el_minimo(supuestos):
    assert derivar(_cfg(potencia_it_mw=0.5), supuestos).fte == 3  # 0,5 MW * 2 = 1 < 3


def test_los_racks_se_redondean_hacia_arriba(supuestos):
    assert derivar(_cfg(potencia_it_mw=0.255), supuestos).racks == 26  # 255 kW / 10 kW = 25,5


def test_la_densidad_de_rack_depende_de_la_refrigeracion(supuestos):
    assert derivar(_cfg(refrigeracion="inmersion"), supuestos).racks == 200  # 10.000 kW / 50 kW
