"""Ajustes por municipio: PUE y WUE reales, factores de pendiente y sismo, emisiones.

El clima entra por los **grados-día de refrigeración** (``grados_dia_refrigeracion``, suma anual
de ``max(0, tmed - 21 °C)`` de Mario). Se convierten a «°C de temperatura media equivalentes»
sobre la referencia (``(gdr - referencia) / grados_dia_por_grado_c``) y a ese exceso se aplican
las sensibilidades por °C del modelo original de Arnau, que usaba la temperatura media anual.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from cpd.costes.supuestos import SupuestosCostes, TramosFactor
from cpd.costes.tipos import Refrigeracion

Vector = NDArray[np.float64]


def _exceso_climatico_c(grados_dia: Vector, supuestos: SupuestosCostes) -> Vector:
    """°C de temperatura media equivalentes por encima (o por debajo) de la referencia."""
    return (grados_dia - supuestos.grados_dia_referencia) / supuestos.grados_dia_por_grado_c


def pue_real(
    grados_dia: Vector,
    refrigeracion: Refrigeracion,
    pue_nominal: float,
    supuestos: SupuestosCostes,
) -> Vector:
    """PUE = nominal + sensibilidad * exceso climático (°C equivalentes), acotado.

    ``pue_nominal`` es el PUE del usuario (``ParametrosCPD.pue``) al clima de referencia.
    """
    tipo = supuestos.tipos_refrigeracion[refrigeracion]
    pue = pue_nominal + tipo.pue_sens_c * _exceso_climatico_c(grados_dia, supuestos)
    return np.clip(pue, supuestos.pue_minimo, supuestos.pue_maximo)


def wue_real(
    grados_dia: Vector, refrigeracion: Refrigeracion, supuestos: SupuestosCostes
) -> Vector:
    """WUE (L/kWh de TI): base + sensibilidad * calor sobre la referencia (mínimo el base).

    Con aire o inmersión la base y la sensibilidad son 0, así que da 0.
    """
    tipo = supuestos.tipos_refrigeracion[refrigeracion]
    exceso = np.maximum(_exceso_climatico_c(grados_dia, supuestos), 0.0)
    return tipo.wue_base + tipo.wue_sens_c * exceso


def _factor_por_tramos(valores: Vector, tramos: TramosFactor) -> Vector:
    """Factor del tramo con límite inferior incluido y superior excluido (NaN si falta el dato)."""
    posicion = np.searchsorted(np.asarray(tramos.desde), valores, side="right") - 1
    factor = np.asarray(tramos.factor)[np.clip(posicion, 0, len(tramos.factor) - 1)]
    return np.where(np.isnan(valores), np.nan, factor)


def factor_pendiente(pendiente_pct: Vector, supuestos: SupuestosCostes) -> Vector:
    """Factor del coste de edificio según la pendiente media (%) por tramos."""
    return _factor_por_tramos(pendiente_pct, supuestos.factor_pendiente)


def factor_sismico(sismicidad_ab_g: Vector, supuestos: SupuestosCostes) -> Vector:
    """Factor del coste de edificio según la aceleración básica (g) en tramos NCSE-02."""
    return _factor_por_tramos(sismicidad_ab_g, supuestos.factor_sismico)


def factor_emisiones(pct_renovable: Vector, supuestos: SupuestosCostes) -> Vector:
    """Factor de emisión (t CO2/MWh) corregido por la cuota renovable de la comunidad.

    ``pct_renovable`` es una fracción 0-1. factor = nacional * [(1 - w) + w * (1 - r) /
    (1 - r_nac)], con ``w`` el peso del mix local: con la renovable nacional da el factor
    nacional; con más baja y con menos sube. Es una corrección simple, no un flujo de red.
    """
    w = supuestos.peso_local_emisiones
    relativo = (1 - pct_renovable) / (1 - supuestos.renovable_nacional)
    return supuestos.factor_emision_nacional_t_mwh * ((1 - w) + w * relativo)
