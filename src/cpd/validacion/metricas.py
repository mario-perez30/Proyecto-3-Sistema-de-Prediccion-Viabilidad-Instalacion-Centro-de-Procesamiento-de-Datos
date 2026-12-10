"""Métricas de clasificación con desbalance extremo: ROC-AUC, PR-AUC y recall@top-k."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike
from sklearn.metrics import average_precision_score, roc_auc_score

NAN = float("nan")


def recall_en_top_k(y: ArrayLike, puntuacion: ArrayLike, k: int) -> float:
    """Fracción de positivos que caen entre los `k` elementos con mayor puntuación.

    Los empates en la frontera se reparten por igual (recall esperado con desempate
    aleatorio), de modo que un clasificador constante obtiene k/N y no un valor arbitrario.
    Devuelve NaN si no hay positivos.
    """
    y_arr = np.asarray(y).astype(int)
    p = np.asarray(puntuacion, dtype=float)
    n_pos = int(y_arr.sum())
    if n_pos == 0:
        return NAN
    k = min(max(int(k), 0), len(p))
    if k == 0:
        return 0.0
    umbral = np.sort(p)[::-1][k - 1]
    por_encima = p > umbral
    empatados = p == umbral
    huecos = k - int(por_encima.sum())
    fraccion = huecos / int(empatados.sum())
    esperados = int(y_arr[por_encima].sum()) + fraccion * int(y_arr[empatados].sum())
    return float(esperados / n_pos)


def k_proporcional(top_k: int, n_fold: int, n_total: int) -> int:
    """`top_k` escalado al tamaño de un fold (al menos 1): misma fracción del territorio."""
    return max(1, round(top_k * n_fold / n_total))


def calcular_metricas(y: ArrayLike, puntuacion: ArrayLike, k: int) -> dict[str, float]:
    """ROC-AUC, PR-AUC (average precision), recall@k y prevalencia de unas predicciones.

    ROC-AUC y PR-AUC son NaN si solo hay una clase (p. ej. un fold sin positivos).
    """
    y_arr = np.asarray(y).astype(int)
    p = np.asarray(puntuacion, dtype=float)
    n_pos = int(y_arr.sum())
    dos_clases = 0 < n_pos < len(y_arr)
    return {
        "roc_auc": float(roc_auc_score(y_arr, p)) if dos_clases else NAN,
        "pr_auc": float(average_precision_score(y_arr, p)) if dos_clases else NAN,
        "recall_top_k": recall_en_top_k(y_arr, p, k),
        "n_positivos": float(n_pos),
        "n": float(len(y_arr)),
        "prevalencia": float(n_pos / len(y_arr)),
    }


def media_desviacion(valores: Sequence[float]) -> dict[str, float]:
    """Media y desviación típica muestral (ddof=1) sin NaN; `n` cuenta los valores válidos."""
    validos = np.array([v for v in valores if not math.isnan(v)], dtype=float)
    if validos.size == 0:
        return {"media": NAN, "desv": NAN, "n": 0}
    desv = float(validos.std(ddof=1)) if validos.size > 1 else 0.0
    return {"media": float(validos.mean()), "desv": desv, "n": int(validos.size)}
