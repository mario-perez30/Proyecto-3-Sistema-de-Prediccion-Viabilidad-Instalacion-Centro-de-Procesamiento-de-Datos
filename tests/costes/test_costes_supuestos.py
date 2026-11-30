"""Coherencia de los supuestos por defecto (sin YAML: constantes y dataclasses congeladas)."""

from __future__ import annotations

import dataclasses

import pytest

from cpd.costes.supuestos import SUPUESTOS, TramosFactor
from cpd.costes.tipos import Refrigeracion, Tier


def test_los_supuestos_son_inmutables():
    with pytest.raises(dataclasses.FrozenInstanceError):
        SUPUESTOS.horas_anio = 1  # type: ignore[misc]


def test_hay_un_tipo_de_refrigeracion_y_un_factor_de_tier_por_cada_miembro_del_enum():
    assert set(SUPUESTOS.tipos_refrigeracion) == set(Refrigeracion)
    assert set(SUPUESTOS.factor_tier) == set(Tier)


@pytest.mark.parametrize("tramos", [SUPUESTOS.factor_pendiente, SUPUESTOS.factor_sismico])
def test_los_tramos_tienen_limites_crecientes_y_un_factor_por_limite(tramos):
    assert len(tramos.desde) == len(tramos.factor)
    assert list(tramos.desde) == sorted(set(tramos.desde))


def test_tramos_decrecientes_se_rechazan():
    with pytest.raises(ValueError, match="creciente"):
        TramosFactor(desde=(0, 10, 5), factor=(1, 1, 1))


def test_el_precio_de_crisis_es_el_spot_medio_de_2022():
    assert SUPUESTOS.precio_crisis_eur_mwh == 167.5
    assert SUPUESTOS.anios_crisis == 2
