"""Ajustes por municipio: PUE y WUE reales, factores de pendiente y sísmico, emisiones."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from p3_planificacion_cpd.costes.parametros import SupuestosCostes, TramosFactor
from p3_planificacion_cpd.enums import Refrigeracion

Vector = NDArray[np.float64]


def pue_real(
    temp_media_c: Vector,
    refrigeracion: Refrigeracion,
    supuestos: SupuestosCostes,
    pue_objetivo: float | None = None,
) -> Vector:
    """PUE = base + sensibilidad * (temperatura media - referencia), acotado.

    Si el usuario fija `pue_objetivo`, este sustituye al PUE base (se entiende a la
    temperatura de referencia) y el ajuste climático se sigue aplicando.
    """
    tipo = supuestos.tipos_refrigeracion[refrigeracion]
    base = tipo.pue_base if pue_objetivo is None else pue_objetivo
    pue = base + tipo.pue_sens_c * (temp_media_c - supuestos.temperatura_referencia_c)
    return np.clip(pue, supuestos.pue_minimo, supuestos.pue_maximo)


def wue_real(
    temp_media_c: Vector, refrigeracion: Refrigeracion, supuestos: SupuestosCostes
) -> Vector:
    """WUE (L/kWh de TI): base + sensibilidad * calor sobre la referencia (mínimo el base).

    Con aire o inmersión la base y la sensibilidad son 0 en la configuración, así que da 0.
    """
    tipo = supuestos.tipos_refrigeracion[refrigeracion]
    exceso = np.maximum(temp_media_c - supuestos.temperatura_referencia_c, 0.0)
    return tipo.wue_base + tipo.wue_sens_c * exceso


def _factor_por_tramos(valores: Vector, tramos: TramosFactor) -> Vector:
    """Factor del tramo con límite inferior incluido y superior excluido."""
    posicion = np.searchsorted(np.asarray(tramos.desde), valores, side="right") - 1
    return np.asarray(tramos.factor)[np.clip(posicion, 0, len(tramos.factor) - 1)]


def factor_pendiente(pendiente_pct: Vector, supuestos: SupuestosCostes) -> Vector:
    """Factor del coste de edificio según la pendiente media (%) por tramos."""
    return _factor_por_tramos(pendiente_pct, supuestos.factor_pendiente)


def factor_sismico(sismicidad_ab_g: Vector, supuestos: SupuestosCostes) -> Vector:
    """Factor del coste de edificio según la aceleración básica (g) en tramos NCSE-02."""
    return _factor_por_tramos(sismicidad_ab_g, supuestos.factor_sismico)


def factor_emisiones(pct_renovable: Vector, supuestos: SupuestosCostes) -> Vector:
    """Factor de emisión (t CO2/MWh) corregido por la cuota renovable de la CCAA.

    factor = nacional * [(1 - w) + w * (1 - r/100) / (1 - r_nac/100)], con `w` el peso del
    mix local. Con la renovable igual a la nacional da el factor nacional; con más renovable
    baja y con menos sube. Es una corrección simple, no un cálculo de flujos de red.
    """
    w = supuestos.peso_local_emisiones
    relativo = (1 - pct_renovable / 100) / (1 - supuestos.pct_renovable_nacional / 100)
    return supuestos.factor_emision_nacional_t_mwh * ((1 - w) + w * relativo)
