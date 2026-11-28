"""Contraste de la nota M1 con los CPD reales y con la probabilidad del modelo de ML."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.stats import spearmanr

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.validacion.metricas import calcular_metricas


def cargar_nota_m1(cfg: dict[str, Any], ruta: Path | None = None) -> pd.DataFrame | None:
    """Lee la nota de M1 (clave y nota) o devuelve None si M1 aún no ha escrito el parquet.

    Lanza ValueError si el parquet existe pero le faltan la clave o la columna de la nota.
    """
    destino = ruta or rutas.GOLD / cfg["entradas"]["nota_m1"]
    if not destino.is_file():
        return None
    tabla = pd.read_parquet(destino)
    clave, nota = cfg["datos"]["clave"], cfg["entradas"]["columna_nota"]
    faltan = [c for c in (clave, nota) if c not in tabla.columns]
    if faltan:
        raise ValueError(f"{destino.name} no tiene las columnas: {', '.join(faltan)}")
    return tabla[[clave, nota]].rename(columns={nota: "nota"})


def contrastar_con_m1(
    df: pd.DataFrame,
    probabilidad: NDArray[np.float64],
    nota_m1: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    probabilidad_final: NDArray[np.float64] | None = None,
) -> dict[str, Any]:
    """Usa la nota de M1 como puntuación de `hay_cpd` y la compara con el modelo de ML.

    Calcula ROC-AUC, PR-AUC y recall@top-k de la nota, la correlación de Spearman entre la
    nota y la probabilidad fuera de muestra del mejor modelo (y, si se pasa, la del modelo
    reentrenado con todo, que es optimista) y cuántos municipios comparten ambos top-k.
    `probabilidad` debe estar alineada con las filas de `df`.
    """
    clave, etiqueta = cfg["datos"]["clave"], cfg["datos"]["etiqueta"]
    top_k = cfg["validacion"]["top_k"]
    base = pd.DataFrame(
        {
            clave: df[clave].to_numpy(),
            "y": df[etiqueta].astype(int).to_numpy(),
            "prob": probabilidad,
        }
    )
    if probabilidad_final is not None:
        base["prob_final"] = probabilidad_final
    unido = base.merge(nota_m1, on=clave, how="inner")
    if unido["nota"].isna().any():
        raise ValueError("La nota de M1 tiene valores nulos en municipios con etiqueta")
    if unido.empty:
        raise ValueError("La nota de M1 no comparte ningún municipio con los indicadores")
    metricas_nota = calcular_metricas(unido["y"], unido["nota"], top_k)
    salida: dict[str, Any] = {
        "disponible": True,
        "n_municipios": int(len(unido)),
        "nota_como_puntuacion": {
            m: metricas_nota[m] for m in ("roc_auc", "pr_auc", "recall_top_k")
        },
        "spearman_prob_oof_vs_nota": _spearman(unido["prob"], unido["nota"]),
        "solape_top_k": _solape_top_k(unido["prob"], unido["nota"], top_k),
        "nota_media_con_cpd": float(unido.loc[unido["y"] == 1, "nota"].mean()),
        "nota_media_sin_cpd": float(unido.loc[unido["y"] == 0, "nota"].mean()),
    }
    if "prob_final" in unido:
        salida["spearman_prob_final_vs_nota"] = _spearman(unido["prob_final"], unido["nota"])
    return salida


def _spearman(a: pd.Series, b: pd.Series) -> dict[str, float]:
    """Coeficiente de Spearman y su p-valor entre dos series."""
    resultado = spearmanr(a, b)
    return {"rho": float(resultado.statistic), "p_valor": float(resultado.pvalue)}


def _solape_top_k(prob: pd.Series, nota: pd.Series, k: int) -> dict[str, float]:
    """Municipios que están a la vez entre los k de mayor probabilidad y los k de mayor nota.

    Los empates de la nota se rompen por el orden de aparición; con una nota de pocos
    decimales el solape es una aproximación.
    """
    top_prob = set(prob.nlargest(k).index)
    top_nota = set(nota.nlargest(k).index)
    return {"k": float(k), "en_comun": float(len(top_prob & top_nota))}
