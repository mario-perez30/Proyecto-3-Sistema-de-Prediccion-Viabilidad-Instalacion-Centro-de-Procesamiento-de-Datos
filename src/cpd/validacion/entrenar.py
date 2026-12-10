"""Entrenamiento y validación cruzada de los modelos."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.pipeline import Pipeline

from cpd.validacion.metricas import calcular_metricas, k_proporcional, media_desviacion
from cpd.validacion.modelos import construir_pipeline, dividir, nombres_modelos
from cpd.validacion.parametros import (
    MIN_POSITIVOS,
    MODELO_REFERENCIA,
    MODELOS_ARBOLES,
    TIPO_ESPACIAL,
    TIPOS_PARTICION,
    Parametros,
)
from cpd.validacion.variables import SeleccionVariables, extraer_xyg, seleccionar_columnas

METRICAS_CLAVE = ("roc_auc", "pr_auc", "recall_top_k")
#: Criterio para elegir el mejor modelo: media del PR-AUC agrupado de la validación espacial.
CRITERIO_SELECCION = "pr_auc"


@dataclass
class ResultadoCV:
    """Resultado de validar un modelo con un tipo de partición.

    ``oof`` tiene forma (repeticiones, municipios): probabilidad fuera de muestra de cada
    municipio en cada repetición. ``folds`` guarda las métricas de cada fold y ``agrupadas`` las
    de todas las predicciones fuera de muestra de una repetición juntas.
    """

    tipo: str
    modelo: str
    oof: np.ndarray
    folds: list[dict[str, float]]
    agrupadas: list[dict[str, float]]

    def resumen(self) -> dict[str, Any]:
        """Media ± desviación de cada métrica por fold y agrupada entre repeticiones."""
        return {
            "por_fold": {m: media_desviacion([f[m] for f in self.folds]) for m in METRICAS_CLAVE},
            "agrupado": {
                m: media_desviacion([a[m] for a in self.agrupadas]) for m in METRICAS_CLAVE
            },
            "n_folds": len(self.folds),
            "n_folds_con_positivos": sum(1 for f in self.folds if f["n_positivos"] > 0),
        }


@dataclass
class ResultadoEntrenamiento:
    """Todo lo que produce :func:`entrenar`: variables, validaciones y modelos reentrenados."""

    seleccion: SeleccionVariables
    x: pd.DataFrame
    y: np.ndarray
    grupos: np.ndarray
    cv: dict[tuple[str, str], ResultadoCV] = field(default_factory=dict)
    mejor_modelo: str = ""
    mejor_arbol: str = ""
    finales: dict[str, Pipeline] = field(default_factory=dict)


def validar_modelo(
    pipeline: Pipeline,
    x: pd.DataFrame,
    y: np.ndarray,
    grupos: np.ndarray,
    tipo: str,
    modelo: str,
    parametros: Parametros,
) -> ResultadoCV:
    """Validación cruzada repetida de ``pipeline``; el preprocesado se reajusta en cada fold.

    Cada repetición usa la semilla ``semilla + repetición``: las particiones cambian entre
    repeticiones pero el resultado completo es reproducible.
    """
    n_total = len(y)
    oof = np.full((parametros.n_repeticiones, n_total), np.nan)
    folds: list[dict[str, float]] = []
    agrupadas: list[dict[str, float]] = []
    for repeticion in range(parametros.n_repeticiones):
        particion = dividir(tipo, y, grupos, parametros.n_splits, parametros.semilla + repeticion)
        for i, (entrena, prueba) in enumerate(particion):
            ajustado = clone(pipeline).fit(x.iloc[entrena], y[entrena])
            oof[repeticion, prueba] = ajustado.predict_proba(x.iloc[prueba])[:, 1]
            k = k_proporcional(parametros.top_k, len(prueba), n_total)
            metricas = calcular_metricas(y[prueba], oof[repeticion, prueba], k)
            folds.append({"repeticion": repeticion, "fold": i, "k": k, **metricas})
        agrupadas.append(calcular_metricas(y, oof[repeticion], parametros.top_k))
    return ResultadoCV(tipo, modelo, oof, folds, agrupadas)


def elegir_mejores(cv: dict[tuple[str, str], ResultadoCV], tipo: str) -> tuple[str, str]:
    """Mejor modelo (sin la referencia) y mejor modelo de árboles por el PR-AUC agrupado."""

    def puntuacion(nombre: str) -> float:
        return cv[(tipo, nombre)].resumen()["agrupado"][CRITERIO_SELECCION]["media"]

    candidatos = [m for m in nombres_modelos() if m != MODELO_REFERENCIA]
    arboles = [m for m in MODELOS_ARBOLES if m in candidatos]
    return max(candidatos, key=puntuacion), max(arboles, key=puntuacion)


def entrenar(
    tabla: pd.DataFrame,
    parametros: Parametros | None = None,
    *,
    tipos: tuple[str, ...] = TIPOS_PARTICION,
    excluir_extra: tuple[str, ...] = (),
    reentrenar: bool = True,
) -> ResultadoEntrenamiento:
    """Valida todos los modelos y reentrena los mejores con todos los datos.

    Selecciona variables sin fuga, ejecuta la validación cruzada repetida de cada modelo en cada
    tipo de partición y, si ``reentrenar``, ajusta con todos los datos el mejor modelo y el
    mejor de árboles según el PR-AUC de la validación espacial (o de la primera disponible).
    """
    parametros = parametros or Parametros()
    seleccion = seleccionar_columnas(tabla, excluir_extra)
    x, y, grupos = extraer_xyg(tabla, seleccion.columnas)
    if y.sum() < MIN_POSITIVOS:
        raise ValueError(f"Solo {int(y.sum())} municipios con CPD (mínimo {MIN_POSITIVOS})")
    resultado = ResultadoEntrenamiento(seleccion, x, y, grupos)
    for tipo in tipos:
        for modelo in nombres_modelos():
            pipeline = construir_pipeline(modelo, parametros)
            resultado.cv[(tipo, modelo)] = validar_modelo(
                pipeline, x, y, grupos, tipo, modelo, parametros
            )
    tipo_decision = TIPO_ESPACIAL if TIPO_ESPACIAL in tipos else tipos[0]
    resultado.mejor_modelo, resultado.mejor_arbol = elegir_mejores(resultado.cv, tipo_decision)
    if reentrenar:
        for nombre in {resultado.mejor_modelo, resultado.mejor_arbol}:
            resultado.finales[nombre] = construir_pipeline(nombre, parametros).fit(x, y)
    return resultado
