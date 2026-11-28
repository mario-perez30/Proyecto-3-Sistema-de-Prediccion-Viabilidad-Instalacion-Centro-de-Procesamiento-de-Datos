"""M1 · Nota territorial: nota 1-10 de viabilidad de un CPD por municipio y dimensión."""

from p3_planificacion_cpd.scoring.calculo import (
    NotasPrecalculadas,
    aplicar_pesos,
    calcular_nota,
    nota_por_percentil,
    nota_por_tramos,
    preparar_notas,
)
from p3_planificacion_cpd.scoring.parametros import Parametros, cargar_parametros

__all__ = [
    "NotasPrecalculadas",
    "Parametros",
    "aplicar_pesos",
    "calcular_nota",
    "cargar_parametros",
    "nota_por_percentil",
    "nota_por_tramos",
    "preparar_notas",
]
