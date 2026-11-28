"""Entrenamiento y validación cruzada de los modelos de M4."""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from sklearn.base import clone
from sklearn.pipeline import Pipeline

from p3_planificacion_cpd.validacion.datos import (
    SeleccionVariables,
    extraer_xyg,
    seleccionar_columnas,
)
from p3_planificacion_cpd.validacion.metricas import (
    calcular_metricas,
    k_proporcional,
    media_desviacion,
)
from p3_planificacion_cpd.validacion.modelos import construir_pipeline, nombres_modelos
from p3_planificacion_cpd.validacion.particion import dividir

METRICAS_CLAVE = ("roc_auc", "pr_auc", "recall_top_k")


@dataclass
class ResultadoCV:
    """Resultado de validar un modelo con un tipo de partición.

    `oof` tiene forma (repeticiones, municipios): probabilidad fuera de muestra de cada
    municipio en cada repetición. `folds` guarda las métricas de cada fold y `agrupadas`
    las de todas las predicciones fuera de muestra de una repetición juntas.
    """

    tipo: str
    modelo: str
    oof: NDArray[np.float64]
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
    """Todo lo que produce `entrenar`: variables, validaciones y modelos reentrenados."""

    seleccion: SeleccionVariables
    x: pd.DataFrame
    y: NDArray[np.int_]
    grupos: NDArray[np.str_]
    cv: dict[tuple[str, str], ResultadoCV] = field(default_factory=dict)
    mejor_modelo: str = ""
    mejor_arbol: str = ""
    finales: dict[str, Pipeline] = field(default_factory=dict)


def validar_modelo(
    pipeline: Pipeline,
    x: pd.DataFrame,
    y: NDArray[np.int_],
    grupos: NDArray[np.str_],
    tipo: str,
    modelo: str,
    cfg: dict[str, Any],
) -> ResultadoCV:
    """Validación cruzada repetida de `pipeline`; el preprocesado se reajusta en cada fold.

    Cada repetición usa la semilla `semilla + repetición`, de modo que las particiones
    cambian entre repeticiones pero el resultado completo es reproducible.
    """
    val, semilla = cfg["validacion"], cfg["semilla"]
    n_total = len(y)
    oof = np.full((val["n_repeticiones"], n_total), np.nan)
    folds: list[dict[str, float]] = []
    agrupadas: list[dict[str, float]] = []
    for rep in range(val["n_repeticiones"]):
        for i, (entrena, prueba) in enumerate(
            dividir(tipo, y, grupos, val["n_splits"], semilla + rep)
        ):
            ajustado = clone(pipeline).fit(x.iloc[entrena], y[entrena])
            oof[rep, prueba] = ajustado.predict_proba(x.iloc[prueba])[:, 1]
            k = k_proporcional(val["top_k"], len(prueba), n_total)
            metricas = calcular_metricas(y[prueba], oof[rep, prueba], k)
            folds.append({"repeticion": rep, "fold": i, "k": k, **metricas})
        agrupadas.append(calcular_metricas(y, oof[rep], val["top_k"]))
    return ResultadoCV(tipo, modelo, oof, folds, agrupadas)


def elegir_mejores(
    cv: dict[tuple[str, str], ResultadoCV], cfg: dict[str, Any], tipo: str
) -> tuple[str, str]:
    """Mejor modelo (sin la referencia) y mejor modelo de árboles por el criterio configurado.

    El criterio es la media del PR-AUC agrupado de la validación `tipo`.
    """
    sel = cfg["seleccion"]
    criterio = sel["criterio"]

    def puntuacion(nombre: str) -> float:
        return cv[(tipo, nombre)].resumen()["agrupado"][criterio]["media"]

    candidatos = [m for m in nombres_modelos(cfg) if m != sel["referencia"]]
    arboles = [m for m in sel["arboles"] if m in candidatos]
    return max(candidatos, key=puntuacion), max(arboles, key=puntuacion)


def entrenar(
    df: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    tipos: tuple[str, ...] | None = None,
    excluir_extra: tuple[str, ...] = (),
    reentrenar: bool = True,
) -> ResultadoEntrenamiento:
    """Valida todos los modelos de la configuración y reentrena los mejores con todos los datos.

    Pasos: selecciona variables sin fuga, ejecuta la validación cruzada repetida de cada
    modelo en cada tipo de partición (`tipos`, por defecto los de la configuración) y,
    si `reentrenar`, ajusta con todos los datos el mejor modelo y el mejor de árboles según
    el PR-AUC de la validación espacial (o de la primera partición disponible).
    """
    tipos = tipos or tuple(cfg["validacion"]["tipos"])
    seleccion = seleccionar_columnas(df, cfg, excluir_extra)
    x, y, grupos = extraer_xyg(df, cfg, seleccion.columnas)
    resultado = ResultadoEntrenamiento(seleccion, x, y, grupos)
    for tipo in tipos:
        for modelo in nombres_modelos(cfg):
            pipeline = construir_pipeline(modelo, cfg, cfg["semilla"])
            resultado.cv[(tipo, modelo)] = validar_modelo(pipeline, x, y, grupos, tipo, modelo, cfg)
    tipo_decision = "espacial" if "espacial" in tipos else tipos[0]
    resultado.mejor_modelo, resultado.mejor_arbol = elegir_mejores(resultado.cv, cfg, tipo_decision)
    if reentrenar:
        for nombre in {resultado.mejor_modelo, resultado.mejor_arbol}:
            resultado.finales[nombre] = construir_pipeline(nombre, cfg, cfg["semilla"]).fit(x, y)
    return resultado
