"""Resumen serializable de la validación: métricas, modelo elegido, contraste y sensibilidad."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from cpd.validacion.contraste import contrastar_con_puntuacion
from cpd.validacion.entrenar import ResultadoEntrenamiento
from cpd.validacion.parametros import (
    ETIQUETA,
    NOMBRES_MODELOS,
    SENSIBILIDAD,
    TIPO_ESPACIAL,
    Parametros,
)


def probabilidad_oof(resultado: ResultadoEntrenamiento, tipo: str, modelo: str) -> np.ndarray:
    """Probabilidad fuera de muestra de cada municipio: media entre las repeticiones."""
    return resultado.cv[(tipo, modelo)].oof.mean(axis=0)


def _tabla_validacion(resultado: ResultadoEntrenamiento, tipo: str) -> dict[str, Any]:
    """Resumen (media ± desv. por fold y agrupado) de cada modelo para un tipo de partición."""
    return {modelo: cv.resumen() for (t, modelo), cv in resultado.cv.items() if t == tipo}


def _contraste(
    resultado: ResultadoEntrenamiento, tabla: pd.DataFrame, parametros: Parametros
) -> dict[str, Any]:
    """Contraste con la puntuación usando las probabilidades espaciales del mejor modelo."""
    mejor = resultado.mejor_modelo
    contraste = contrastar_con_puntuacion(
        tabla,
        probabilidad_oof(resultado, TIPO_ESPACIAL, mejor),
        parametros,
        probabilidad_final=resultado.finales[mejor].predict_proba(resultado.x)[:, 1],
    )
    contraste["modelo"] = mejor
    return contraste


def evaluar(
    resultado: ResultadoEntrenamiento,
    tabla: pd.DataFrame,
    parametros: Parametros | None = None,
    sensibilidad: dict[str, ResultadoEntrenamiento] | None = None,
) -> dict[str, Any]:
    """Resume la validación en un diccionario serializable a JSON.

    Incluye la prevalencia base, las métricas de cada modelo en cada partición (espacial y
    aleatoria), el modelo elegido, las variables usadas y descartadas, el contraste con la
    puntuación de viabilidad (``disponible = False`` si la tabla no la trae) y la sensibilidad.
    """
    parametros = parametros or Parametros()
    n_positivos = int(tabla[ETIQUETA].astype(int).sum())
    tipos = sorted({t for t, _ in resultado.cv})
    salida: dict[str, Any] = {
        "semilla": parametros.semilla,
        "n_municipios": int(len(tabla)),
        "n_positivos": n_positivos,
        "prevalencia": n_positivos / len(tabla),
        "validacion_cruzada": {
            "n_splits": parametros.n_splits,
            "n_repeticiones": parametros.n_repeticiones,
            "top_k": parametros.top_k,
        },
        "modelos_comparados": NOMBRES_MODELOS,
        "variables": list(resultado.seleccion.columnas),
        "variables_descartadas": resultado.seleccion.descartadas,
        "modelos": {tipo: _tabla_validacion(resultado, tipo) for tipo in tipos},
        "mejor_modelo": resultado.mejor_modelo,
        "mejor_modelo_arboles": resultado.mejor_arbol,
        "contraste_puntuacion": _contraste(resultado, tabla, parametros),
    }
    if sensibilidad:
        salida["sensibilidad"] = {
            nombre: {
                "descripcion": SENSIBILIDAD[nombre]["descripcion"],
                "variables": list(res.seleccion.columnas),
                "modelos": _tabla_validacion(res, TIPO_ESPACIAL),
            }
            for nombre, res in sensibilidad.items()
        }
    return salida
