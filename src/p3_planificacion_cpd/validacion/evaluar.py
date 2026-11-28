"""Evaluación de M4: resumen de métricas, contraste con M1 y sensibilidad."""

from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from p3_planificacion_cpd.validacion.contraste import contrastar_con_m1
from p3_planificacion_cpd.validacion.entrenar import ResultadoEntrenamiento


def probabilidad_oof(
    resultado: ResultadoEntrenamiento, tipo: str, modelo: str
) -> NDArray[np.float64]:
    """Probabilidad fuera de muestra de cada municipio: media entre las repeticiones."""
    return resultado.cv[(tipo, modelo)].oof.mean(axis=0)


def _tabla_validacion(resultado: ResultadoEntrenamiento, tipo: str) -> dict[str, Any]:
    """Resumen (media ± desv. por fold y agrupado) de cada modelo para un tipo de partición."""
    return {modelo: cv.resumen() for (t, modelo), cv in resultado.cv.items() if t == tipo}


def evaluar(
    resultado: ResultadoEntrenamiento,
    df: pd.DataFrame,
    cfg: dict[str, Any],
    nota_m1: pd.DataFrame | None = None,
    sensibilidad: dict[str, ResultadoEntrenamiento] | None = None,
) -> dict[str, Any]:
    """Resume la validación en un diccionario serializable a JSON.

    Incluye la prevalencia base, las métricas de cada modelo en cada partición (espacial y
    aleatoria), el modelo elegido, las variables usadas y descartadas, el contraste con la
    nota M1 (si `nota_m1` existe; si no, `disponible = False`) y los análisis de sensibilidad.
    """
    etiqueta = cfg["datos"]["etiqueta"]
    n_pos = int(df[etiqueta].astype(int).sum())
    tipos = sorted({t for t, _ in resultado.cv})
    salida: dict[str, Any] = {
        "semilla": cfg["semilla"],
        "n_municipios": int(len(df)),
        "n_positivos": n_pos,
        "prevalencia": n_pos / len(df),
        "validacion_cruzada": {
            "n_splits": cfg["validacion"]["n_splits"],
            "n_repeticiones": cfg["validacion"]["n_repeticiones"],
            "top_k": cfg["validacion"]["top_k"],
        },
        "variables": list(resultado.seleccion.columnas),
        "variables_descartadas": resultado.seleccion.descartadas,
        "modelos": {tipo: _tabla_validacion(resultado, tipo) for tipo in tipos},
        "mejor_modelo": resultado.mejor_modelo,
        "mejor_modelo_arboles": resultado.mejor_arbol,
        "contraste_m1": _contraste(resultado, df, cfg, nota_m1),
    }
    if sensibilidad:
        salida["sensibilidad"] = {
            nombre: {
                "descripcion": cfg["sensibilidad"][nombre]["descripcion"],
                "variables": list(res.seleccion.columnas),
                "modelos": _tabla_validacion(res, "espacial"),
            }
            for nombre, res in sensibilidad.items()
        }
    return salida


def _contraste(
    resultado: ResultadoEntrenamiento,
    df: pd.DataFrame,
    cfg: dict[str, Any],
    nota_m1: pd.DataFrame | None,
) -> dict[str, Any]:
    """Contraste con M1 usando las probabilidades espaciales del mejor modelo."""
    if nota_m1 is None:
        return {
            "disponible": False,
            "motivo": f"No existe data/gold/{cfg['entradas']['nota_m1']} (lo escribe M1)",
        }
    mejor = resultado.mejor_modelo
    final = resultado.finales[mejor].predict_proba(resultado.x)[:, 1]
    contraste = contrastar_con_m1(
        df,
        probabilidad_oof(resultado, "espacial", mejor),
        nota_m1,
        cfg,
        probabilidad_final=final,
    )
    contraste["modelo"] = mejor
    return contraste
