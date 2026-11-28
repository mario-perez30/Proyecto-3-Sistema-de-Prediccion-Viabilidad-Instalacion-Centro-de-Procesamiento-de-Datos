"""M2 · Modelo paramétrico de CAPEX y OPEX de un CPD por municipio."""

from p3_planificacion_cpd.costes.avisos import avisos_encaje
from p3_planificacion_cpd.costes.modelo import calcular_costes, serie_opex
from p3_planificacion_cpd.costes.parametros import (
    DerivadosCPD,
    ParametrosCPD,
    SupuestosCostes,
    cargar_supuestos,
    derivar,
)
from p3_planificacion_cpd.costes.prevision import cargar_prevision

__all__ = [
    "DerivadosCPD",
    "ParametrosCPD",
    "SupuestosCostes",
    "avisos_encaje",
    "calcular_costes",
    "cargar_prevision",
    "cargar_supuestos",
    "derivar",
    "serie_opex",
]
