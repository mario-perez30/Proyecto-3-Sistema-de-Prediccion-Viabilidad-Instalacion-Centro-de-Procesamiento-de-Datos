"""Backtesting de origen rodante (ventana expansiva) sin fuga de datos.

En cada origen, cada modelo recibe únicamente los meses anteriores a él y prevé hasta
`horizonte_max` meses; después se compara con lo observado. Ningún dato posterior al origen
llega a un ajuste.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from p3_planificacion_cpd.forecast import metricas
from p3_planificacion_cpd.forecast.modelos import Modelo

COLUMNAS = ["modelo", "origen", "horizonte", "fecha", "real", "prevision"]
MESES_ANIO = 12


def generar_origenes(indice: pd.DatetimeIndex, cfg: dict[str, Any]) -> list[pd.Timestamp]:
    """Orígenes (primer mes previsto) desde `origen_inicial`, cada `paso_origen_meses` meses.

    Un origen solo vale si quedan al menos `min_meses_reales` meses observados desde él.
    """
    bt = cfg["backtesting"]
    ultimo = indice.max()
    limite = ultimo - pd.DateOffset(months=bt["min_meses_reales"] - 1)
    origenes = []
    origen = pd.Timestamp(bt["origen_inicial"])
    while origen <= limite:
        origenes.append(origen)
        origen = origen + pd.DateOffset(months=bt["paso_origen_meses"])
    if not origenes:
        raise ValueError("La serie es demasiado corta para generar orígenes de backtesting")
    return origenes


def ejecutar_backtest(
    serie: pd.Series, modelos: Mapping[str, Modelo], cfg: dict[str, Any]
) -> pd.DataFrame:
    """Previsiones fuera de muestra de cada modelo en cada origen.

    Devuelve una fila por (modelo, origen, horizonte) con columnas `COLUMNAS`. El
    entrenamiento es siempre `serie` estrictamente anterior al origen; si una previsión
    sale más allá del último dato observado, ese horizonte se omite.
    """
    horizonte_max = cfg["backtesting"]["horizonte_max"]
    filas: list[dict[str, Any]] = []
    for origen in generar_origenes(serie.index, cfg):
        entrenamiento = serie[serie.index < origen]
        for nombre, modelo in modelos.items():
            prevision = modelo(entrenamiento, horizonte_max, cfg)
            for horizonte, (fecha, valor) in enumerate(prevision.items(), start=1):
                if fecha not in serie.index:
                    continue
                filas.append(
                    {
                        "modelo": nombre,
                        "origen": origen,
                        "horizonte": horizonte,
                        "fecha": fecha,
                        "real": float(serie.loc[fecha]),
                        "prevision": float(valor),
                    }
                )
    return pd.DataFrame(filas, columns=COLUMNAS)


def excluir_crisis(errores: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Quita las filas cuyo mes evaluado cae en la crisis (la evaluación «sin crisis»).

    Solo se filtra qué meses se puntúan; los modelos se entrenan igual con todo el pasado.
    """
    inicio, fin = pd.Timestamp(cfg["crisis"]["inicio"]), pd.Timestamp(cfg["crisis"]["fin"])
    return errores[(errores["fecha"] < inicio) | (errores["fecha"] > fin)]


def _metricas_bloque(bloque: pd.DataFrame) -> dict[str, float | int]:
    """MAE, RMSE y MAPE de un bloque de filas más su número de observaciones."""
    real, prevision = bloque["real"].to_numpy(), bloque["prevision"].to_numpy()
    return {
        "mae": metricas.mae(real, prevision),
        "rmse": metricas.rmse(real, prevision),
        "mape": metricas.mape(real, prevision),
        "n": len(bloque),
    }


def resumir_por_banda(errores: pd.DataFrame, cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Métricas por modelo y banda de horizonte: ``{modelo: {banda: {mae, rmse, mape, n}}}``."""
    bandas = cfg["backtesting"]["bandas_horizonte"]
    resumen: dict[str, dict[str, Any]] = {}
    for modelo, grupo in errores.groupby("modelo", sort=False):
        resumen[str(modelo)] = {}
        for banda, (minimo, maximo) in bandas.items():
            bloque = grupo[grupo["horizonte"].between(minimo, maximo)]
            if not bloque.empty:
                resumen[str(modelo)][banda] = _metricas_bloque(bloque)
    return resumen


def mae_por_horizonte(errores: pd.DataFrame) -> pd.DataFrame:
    """MAE de cada modelo (columnas) en cada horizonte (filas)."""
    absoluto = (errores["real"] - errores["prevision"]).abs()
    return absoluto.groupby([errores["horizonte"], errores["modelo"]]).mean().unstack("modelo")


def errores_log_anuales(errores: pd.DataFrame, modelo: str) -> dict[int, np.ndarray]:
    """Error logarítmico de la media de 12 meses: ``{año de previsión: log(real/prevista)}``.

    El año 1 agrupa los horizontes 1-12 y el año 2 los 13-24. Solo cuentan los orígenes con
    los 12 meses observados; las medias de real y de previsión se hacen sobre esos 12.
    """
    sub = errores[errores["modelo"] == modelo]
    resultado: dict[int, list[float]] = {}
    for (_origen, bloque_anio), grupo in sub.groupby(
        ["origen", (sub["horizonte"] - 1) // MESES_ANIO + 1]
    ):
        if len(grupo) < MESES_ANIO:
            continue
        resultado.setdefault(int(bloque_anio), []).append(
            math.log(grupo["real"].mean() / grupo["prevision"].mean())
        )
    return {anio: np.array(valores) for anio, valores in resultado.items()}
