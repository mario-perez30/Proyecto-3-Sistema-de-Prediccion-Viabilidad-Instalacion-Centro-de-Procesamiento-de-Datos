"""Contraste de la puntuación de viabilidad (0-100) con los CPD reales y con el clasificador.

La puntuación oficial es la de ``cpd.viabilidad.puntuar`` (columna ``puntuacion`` y una
``nota_<dimension>`` por dimensión). Aquí se usa como si fuera la probabilidad de un clasificador
de ``hay_cpd`` y se mide con las mismas métricas que los modelos de ML, de modo que la
comparación es directa. No sustituye a ``viabilidad.validar_con_cpd_existentes`` (percentiles),
que sigue siendo la validación del propio módulo de viabilidad.

Aviso de interpretación: los pesos por defecto de la puntuación se ajustaron mirando estos
mismos CPD, así que el contraste **no es independiente** y es optimista.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from cpd.validacion.metricas import calcular_metricas
from cpd.validacion.parametros import (
    CLAVE,
    COLUMNA_PUNTUACION,
    ETIQUETA,
    PREFIJO_NOTA,
    Parametros,
)

METRICAS_PUNTUACION = ("roc_auc", "pr_auc", "recall_top_k")
COLUMNA_EXCLUIDO = "excluido"


def hay_puntuacion(tabla: pd.DataFrame) -> bool:
    """¿Trae la tabla la puntuación de viabilidad con algún valor?"""
    return COLUMNA_PUNTUACION in tabla and bool(tabla[COLUMNA_PUNTUACION].notna().any())


def _metricas_de(y: pd.Series, puntuacion: pd.Series, top_k: int) -> dict[str, float]:
    """ROC-AUC, PR-AUC y recall@top-k de una puntuación; ``recall_top_k_azar`` = k / n."""
    metricas = calcular_metricas(y, puntuacion, top_k)
    salida = {m: metricas[m] for m in METRICAS_PUNTUACION}
    salida["recall_top_k_azar"] = min(top_k, len(y)) / len(y)
    return salida


def _spearman(a: pd.Series, b: pd.Series) -> dict[str, float]:
    """Coeficiente de Spearman y su p-valor entre dos series."""
    if a.nunique() < 2 or b.nunique() < 2:  # correlación indefinida con una serie constante
        return {"rho": float("nan"), "p_valor": float("nan")}
    resultado = spearmanr(a, b)
    return {"rho": float(resultado.statistic), "p_valor": float(resultado.pvalue)}


def _solape_top_k(a: pd.Series, b: pd.Series, k: int) -> dict[str, float]:
    """Municipios que están a la vez entre los k mayores de ``a`` y los k mayores de ``b``.

    Los empates se rompen por el orden de aparición; con una nota de un decimal el solape es
    aproximado.
    """
    return {
        "k": float(k),
        "en_comun": float(len(set(a.nlargest(k).index) & set(b.nlargest(k).index))),
    }


def contrastar_con_puntuacion(
    tabla: pd.DataFrame,
    probabilidad: np.ndarray,
    parametros: Parametros | None = None,
    *,
    probabilidad_final: np.ndarray | None = None,
) -> dict[str, Any]:
    """Compara la puntuación de viabilidad con ``hay_cpd`` y con la probabilidad del modelo ML.

    Calcula ROC-AUC, PR-AUC y recall@top-k de la puntuación global y de cada nota por dimensión,
    la correlación de Spearman entre la puntuación y la probabilidad fuera de muestra del mejor
    modelo (y, si se pasa, la del modelo reentrenado con todo, que es optimista), cuántos
    municipios comparten ambos top-k y la puntuación media con y sin CPD. Si la tabla trae
    ``excluido``, repite las métricas solo con los municipios candidatos (los que no filtra la
    puntuación). ``probabilidad`` debe estar alineada con las filas de ``tabla``.
    """
    parametros = parametros or Parametros()
    if not hay_puntuacion(tabla):
        return {
            "disponible": False,
            "motivo": f"La tabla no trae la columna '{COLUMNA_PUNTUACION}'",
        }
    base = pd.DataFrame(
        {
            CLAVE: tabla[CLAVE].to_numpy(),
            "y": tabla[ETIQUETA].astype(int).to_numpy(),
            "prob": np.asarray(probabilidad, dtype=float),
            "puntuacion": tabla[COLUMNA_PUNTUACION].to_numpy(dtype=float),
        }
    )
    if probabilidad_final is not None:
        base["prob_final"] = np.asarray(probabilidad_final, dtype=float)
    if COLUMNA_EXCLUIDO in tabla:
        base["candidato"] = ~tabla[COLUMNA_EXCLUIDO].astype(bool).to_numpy()
    notas = [c for c in tabla.columns if c.startswith(PREFIJO_NOTA)]
    for nota in notas:
        base[nota] = tabla[nota].to_numpy(dtype=float)
    valido = base[base["puntuacion"].notna()].reset_index(drop=True)
    k = parametros.top_k
    salida: dict[str, Any] = {
        "disponible": True,
        "n_municipios": int(len(valido)),
        "n_sin_puntuacion": int(len(base) - len(valido)),
        "puntuacion_como_clasificador": _metricas_de(valido["y"], valido["puntuacion"], k),
        "por_dimension": {
            nota.removeprefix(PREFIJO_NOTA): _metricas_de(
                valido.loc[valido[nota].notna(), "y"], valido.loc[valido[nota].notna(), nota], k
            )
            for nota in notas
            if valido[nota].notna().any()
        },
        "spearman_prob_oof_vs_puntuacion": _spearman(valido["prob"], valido["puntuacion"]),
        "solape_top_k": _solape_top_k(valido["prob"], valido["puntuacion"], k),
        "puntuacion_media_con_cpd": float(valido.loc[valido["y"] == 1, "puntuacion"].mean()),
        "puntuacion_media_sin_cpd": float(valido.loc[valido["y"] == 0, "puntuacion"].mean()),
    }
    if "prob_final" in valido:
        salida["spearman_prob_final_vs_puntuacion"] = _spearman(
            valido["prob_final"], valido["puntuacion"]
        )
    if "candidato" in valido:
        candidatos = valido[valido["candidato"]]
        salida["solo_candidatos"] = {
            "n_municipios": int(len(candidatos)),
            "n_con_cpd": int(candidatos["y"].sum()),
            "n_con_cpd_excluidos": int(valido.loc[~valido["candidato"], "y"].sum()),
            "puntuacion_como_clasificador": _metricas_de(
                candidatos["y"], candidatos["puntuacion"], k
            ),
        }
    return salida
