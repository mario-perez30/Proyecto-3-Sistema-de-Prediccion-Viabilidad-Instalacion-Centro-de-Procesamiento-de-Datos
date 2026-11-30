"""Validación adicional con CPD reales: clasificador de ML sobre ``hay_cpd``.

Complementa a ``cpd.viabilidad.validar_con_cpd_existentes`` (percentiles de la puntuación) con
un clasificador entrenado con validación cruzada espacial por comunidad autónoma, que responde a
dos preguntas: ¿explican las variables territoriales dónde ha instalado CPD el mercado? y
¿qué tan bien separa la puntuación de viabilidad (0-100) los municipios con CPD de los demás?
"""

from cpd.validacion.contraste import contrastar_con_puntuacion
from cpd.validacion.ejecutar import ejecutar
from cpd.validacion.entrenar import entrenar
from cpd.validacion.evaluar import evaluar
from cpd.validacion.objetivo import anadir_objetivo, asignar_cpd, cargar_contornos
from cpd.validacion.parametros import Parametros
from cpd.validacion.variables import seleccionar_columnas

__all__ = [
    "Parametros",
    "anadir_objetivo",
    "asignar_cpd",
    "cargar_contornos",
    "contrastar_con_puntuacion",
    "ejecutar",
    "entrenar",
    "evaluar",
    "seleccionar_columnas",
]
