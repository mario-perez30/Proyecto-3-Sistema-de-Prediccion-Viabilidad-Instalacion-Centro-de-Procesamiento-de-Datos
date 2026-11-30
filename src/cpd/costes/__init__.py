"""M2 · Costes: CAPEX y OPEX de un CPD en cada municipio.

Uso desde el dashboard::

    from cpd.costes import ConfiguracionCPD, calcular_costes, cargar_prevision, serie_opex

    prevision = cargar_prevision()                       # una vez (CSV de Mario)
    cfg = ConfiguracionCPD.crear(50, "III", "evaporativa", factor_carga=0.7)
    tabla = calcular_costes(indicadores, cfg, prevision)  # una fila por municipio
"""

from cpd.costes.avisos import avisos_encaje
from cpd.costes.configuracion import PRESETS, ConfiguracionCPD, derivar
from cpd.costes.ejecucion import ResumenCostes, ejecutar
from cpd.costes.modelo import calcular_costes, serie_opex
from cpd.costes.prevision import cargar_prevision
from cpd.costes.supuestos import SUPUESTOS, SupuestosCostes
from cpd.costes.tipos import PresetTamano, Refrigeracion, Terreno, Tier

__all__ = [
    "PRESETS",
    "SUPUESTOS",
    "ConfiguracionCPD",
    "PresetTamano",
    "Refrigeracion",
    "ResumenCostes",
    "SupuestosCostes",
    "Terreno",
    "Tier",
    "avisos_encaje",
    "calcular_costes",
    "cargar_prevision",
    "derivar",
    "ejecutar",
    "serie_opex",
]
