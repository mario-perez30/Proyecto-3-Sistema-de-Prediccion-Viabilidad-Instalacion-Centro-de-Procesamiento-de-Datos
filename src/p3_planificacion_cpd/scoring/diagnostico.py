"""Diagnóstico de la nota (Gate 2): extremos del ranking, CCAA, CPD existentes y redundancias.

Todas las funciones reciben la tabla de notas de `calcular_nota` y devuelven estructuras
sencillas (listas de diccionarios) que se vuelcan tal cual a `reports/metricas/*.json`.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from p3_planificacion_cpd.enums import Dimension
from p3_planificacion_cpd.scoring.calculo import (
    COLUMNA_GLOBAL,
    COLUMNA_RANKING,
    PREFIJO_NOTA,
)

COLUMNAS_DIMENSION = [PREFIJO_NOTA + dim.value for dim in Dimension]
COLUMNAS_FILA = ["cod_ine", "nombre", "provincia", *COLUMNAS_DIMENSION, COLUMNA_GLOBAL, "ranking"]


def _filas(tabla: pd.DataFrame) -> list[dict[str, Any]]:
    """Filas de `tabla` con las columnas de presentación, como diccionarios."""
    return tabla[COLUMNAS_FILA].to_dict(orient="records")


def extremos(nota: pd.DataFrame, n_top: int, n_bottom: int) -> dict[str, list[dict[str, Any]]]:
    """Los `n_top` mejores y los `n_bottom` peores municipios por ranking."""
    ordenada = nota.sort_values([COLUMNA_RANKING, "cod_ine"])
    return {"top": _filas(ordenada.head(n_top)), "bottom": _filas(ordenada.tail(n_bottom))}


def nota_media_por_ccaa(
    nota: pd.DataFrame, indicadores: pd.DataFrame, nombres: dict[str, str]
) -> list[dict[str, Any]]:
    """Nota global media, mínima y máxima de los municipios de cada CCAA (de mejor a peor)."""
    unido = nota.merge(indicadores[["cod_ine", "cod_ccaa_ine"]], on="cod_ine", how="left")
    agrupado = unido.groupby("cod_ccaa_ine")[COLUMNA_GLOBAL].agg(["mean", "min", "max", "count"])
    agrupado = agrupado.sort_values("mean", ascending=False)
    return [
        {
            "cod_ccaa": codigo,
            "ccaa": nombres.get(codigo, codigo),
            "nota_media": round(float(fila["mean"]), 2),
            "nota_min": float(fila["min"]),
            "nota_max": float(fila["max"]),
            "municipios": int(fila["count"]),
        }
        for codigo, fila in agrupado.iterrows()
    ]


def posicion_cpd_existentes(
    nota: pd.DataFrame, indicadores: pd.DataFrame, fracciones: list[float]
) -> dict[str, Any]:
    """Dónde caen en el ranking los municipios con CPD existente.

    El percentil de un municipio es `100 · (1 - (ranking - 1) / N)`: 100 es el mejor. Se cuenta
    cuántos están dentro de cada fracción superior del ranking (p. ej. 0,10 = top 10 %).
    """
    total = len(nota)
    con_cpd = nota.merge(indicadores[["cod_ine", "hay_cpd", "n_cpd_existentes"]], on="cod_ine")
    con_cpd = con_cpd[con_cpd["hay_cpd"]].copy()
    con_cpd["percentil"] = 100 * (1 - (con_cpd[COLUMNA_RANKING] - 1) / total)
    dentro = {
        f"top_{round(fraccion * 100)}_pct": int(
            (con_cpd[COLUMNA_RANKING] <= fraccion * total).sum()
        )
        for fraccion in fracciones
    }
    detalle = con_cpd.sort_values(COLUMNA_RANKING)[
        ["cod_ine", "nombre", "n_cpd_existentes", COLUMNA_GLOBAL, COLUMNA_RANKING, "percentil"]
    ]
    return {
        "municipios_con_cpd": len(con_cpd),
        "percentil_mediano": round(float(con_cpd["percentil"].median()), 1),
        "percentil_medio": round(float(con_cpd["percentil"].mean()), 1),
        "dentro_del_top": dentro,
        "detalle": detalle.round({"percentil": 1}).to_dict(orient="records"),
    }


def casos_concretos(nota: pd.DataFrame, codigos: dict[str, str]) -> list[dict[str, Any]]:
    """Notas completas de los municipios indicados (código INE -> etiqueta)."""
    seleccion = nota.set_index("cod_ine").loc[list(codigos)].reset_index()
    filas = _filas(seleccion)
    return [{"caso": codigos[fila["cod_ine"]], **fila} for fila in filas]


def correlacion_dimensiones(nota: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Matriz de correlación de Spearman entre las notas de dimensión (detecta redundancias)."""
    matriz = nota[COLUMNAS_DIMENSION].corr(method="spearman")
    matriz.index = [c.removeprefix(PREFIJO_NOTA) for c in matriz.index]
    matriz.columns = [c.removeprefix(PREFIJO_NOTA) for c in matriz.columns]
    return {
        fila: {col: round(float(v), 3) for col, v in serie.items()}
        for fila, serie in matriz.iterrows()
    }


def pares_mas_correlacionados(
    correlaciones: dict[str, dict[str, float]], n: int
) -> list[dict[str, Any]]:
    """Los `n` pares de dimensiones con mayor correlación absoluta."""
    nombres = list(correlaciones)
    pares = [
        {"a": a, "b": b, "spearman": correlaciones[a][b]}
        for i, a in enumerate(nombres)
        for b in nombres[i + 1 :]
    ]
    return sorted(pares, key=lambda par: abs(par["spearman"]), reverse=True)[:n]


def distribucion(nota: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Resumen (mínimo, cuartiles, máximo, media) de cada nota de dimensión y de la global."""
    resumen = nota[[*COLUMNAS_DIMENSION, COLUMNA_GLOBAL]].describe().T
    resumen = resumen[["min", "25%", "50%", "75%", "max", "mean"]].round(2)
    return {fila: {k: float(v) for k, v in serie.items()} for fila, serie in resumen.iterrows()}
