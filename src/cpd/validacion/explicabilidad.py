"""Explicabilidad: SHAP (``TreeExplainer``) del mejor modelo de árboles."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap
from scipy.stats import spearmanr
from sklearn.pipeline import Pipeline

from cpd.validacion.parametros import Parametros

SALIDA_PROBABILIDAD = "probabilidad de CPD (clase 1)"
SALIDA_LOGIT = "log-odds de CPD (clase 1)"
#: Eje de salida de SHAP que corresponde a la clase «hay CPD».
CLASE_POSITIVA = 1


def _muestrear(x: pd.DataFrame, parametros: Parametros) -> pd.DataFrame:
    """``x`` entero o una muestra aleatoria reproducible de ``shap_max_filas`` filas."""
    if len(x) <= parametros.shap_max_filas:
        return x
    return x.sample(n=parametros.shap_max_filas, random_state=parametros.semilla).sort_index()


def explicar(
    pipeline: Pipeline, x: pd.DataFrame, parametros: Parametros | None = None
) -> tuple[shap.Explanation, dict[str, Any]]:
    """Calcula los SHAP de un Pipeline de árboles ya reentrenado y resume su importancia.

    El imputador se aplica fuera del explicador y ``TreeExplainer`` actúa solo sobre el
    clasificador. La salida explicada es la probabilidad de la clase 1 (Random Forest) o los
    log-odds (gradient boosting). Comprueba la aditividad y lanza ``ValueError`` si falla.
    """
    parametros = parametros or Parametros()
    muestra = _muestrear(x, parametros)
    transformada = pd.DataFrame(
        pipeline[:-1].transform(muestra), columns=muestra.columns, index=muestra.index
    )
    clasificador = pipeline[-1]
    explicacion = shap.TreeExplainer(clasificador)(transformada)
    if explicacion.values.ndim == 3:  # un eje por clase: nos quedamos con la clase 1
        explicacion = explicacion[..., CLASE_POSITIVA]
        esperado = clasificador.predict_proba(transformada.to_numpy())[:, CLASE_POSITIVA]
        salida = SALIDA_PROBABILIDAD
    else:
        esperado = clasificador.decision_function(transformada.to_numpy())
        salida = SALIDA_LOGIT
    reconstruido = np.asarray(explicacion.base_values) + explicacion.values.sum(axis=1)
    error = float(np.abs(reconstruido - esperado).max())
    if error > parametros.tolerancia_aditividad:
        raise ValueError(f"SHAP no es aditivo: error máximo {error:.4g} sobre {salida}")
    resumen = {
        "salida_explicada": salida,
        "n_filas": int(len(muestra)),
        "error_aditividad_max": error,
        "importancia": _importancia(explicacion),
    }
    return explicacion, resumen


def _importancia(explicacion: shap.Explanation) -> list[dict[str, Any]]:
    """Importancia global: media del |SHAP| por variable y signo de su relación con el valor.

    ``relacion_spearman`` es la correlación entre el valor de la variable y su SHAP: positiva si
    valores altos empujan hacia «hay CPD». Es descriptiva del modelo, no causal.
    """
    valores = np.abs(explicacion.values).mean(axis=0)
    total = float(valores.sum())
    filas: list[dict[str, Any]] = []
    for j, nombre in enumerate(explicacion.feature_names):
        datos, shaps = explicacion.data[:, j], explicacion.values[:, j]
        constante = np.ptp(datos) == 0 or np.ptp(shaps) == 0
        rho = float("nan") if constante else float(spearmanr(datos, shaps).statistic)
        filas.append(
            {
                "variable": nombre,
                "media_abs_shap": float(valores[j]),
                "porcentaje": float(valores[j] / total) if total else float("nan"),
                "relacion_spearman": rho,
            }
        )
    return sorted(filas, key=lambda f: f["media_abs_shap"], reverse=True)
