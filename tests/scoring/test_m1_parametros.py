"""Tests de la carga y validación de `config/scoring.yaml`."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.enums import Dimension, Sentido
from p3_planificacion_cpd.scoring.parametros import Metodo, cargar_parametros


def _cfg() -> dict[str, Any]:
    return copy.deepcopy(cargar_yaml("scoring"))


def test_config_real_cubre_las_10_dimensiones_con_sus_indicadores():
    params = cargar_parametros()

    assert {ind.dimension for ind in params.indicadores} == set(Dimension)
    assert len(params.indicadores) == 20
    sismica = params.indicadores_de(Dimension.SISMICIDAD)[0]
    assert sismica.metodo == Metodo.TRAMOS
    assert params.indicadores_de(Dimension.ENERGIA)[0].sentido == Sentido.MENOR_MEJOR
    assert params.nota_neutra == 5.5


def test_tramos_reales_son_los_de_la_ncse_02():
    tramos = cargar_parametros().tramos

    assert [(t.hasta, t.nota) for t in tramos] == [
        (0.04, 10),
        (0.08, 8),
        (0.12, 6),
        (0.16, 4),
        (None, 2),
    ]


def test_rechaza_dimension_ausente():
    cfg = _cfg()
    del cfg["dimensiones"]["terreno"]
    with pytest.raises(ValueError, match="Dimensiones"):
        cargar_parametros(cfg)


def test_rechaza_peso_interno_negativo_o_suma_cero():
    cfg = _cfg()
    cfg["dimensiones"]["latencia"]["dist_ixp_km"]["peso"] = -1
    with pytest.raises(ValueError, match="≥ 0"):
        cargar_parametros(cfg)
    cfg = _cfg()
    cfg["dimensiones"]["latencia"]["dist_ixp_km"]["peso"] = 0
    with pytest.raises(ValueError, match="mayor que 0"):
        cargar_parametros(cfg)


def test_rechaza_sentido_desconocido():
    cfg = _cfg()
    cfg["dimensiones"]["latencia"]["dist_ixp_km"]["sentido"] = "arriba"
    with pytest.raises(ValueError):
        cargar_parametros(cfg)


def test_rechaza_tramos_desordenados_o_sin_ultimo_abierto():
    cfg = _cfg()
    cfg["tramos_sismicos"][1]["hasta"] = 0.03
    with pytest.raises(ValueError, match="crecientes"):
        cargar_parametros(cfg)
    cfg = _cfg()
    cfg["tramos_sismicos"] = cfg["tramos_sismicos"][:-1]
    with pytest.raises(ValueError, match="sin 'hasta'"):
        cargar_parametros(cfg)


def test_rechaza_nota_de_tramo_fuera_de_escala_y_neutra_fuera_de_escala():
    cfg = _cfg()
    cfg["tramos_sismicos"][0]["nota"] = 11
    with pytest.raises(ValueError, match="sale de"):
        cargar_parametros(cfg)
    cfg = _cfg()
    cfg["escala"]["nota_neutra"] = 0
    with pytest.raises(ValueError, match="escala"):
        cargar_parametros(cfg)


def test_rechaza_columna_repetida_entre_dimensiones():
    cfg = _cfg()
    cfg["dimensiones"]["latencia"]["dist_autopista_km"] = {"sentido": "menor_mejor", "peso": 1}
    with pytest.raises(ValueError, match="más de un indicador"):
        cargar_parametros(cfg)
