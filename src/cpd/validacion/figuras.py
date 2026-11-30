"""Figuras de la validación: comparación de validaciones, curvas PR, SHAP y contraste."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
import shap
from sklearn.metrics import precision_recall_curve

matplotlib.use("Agg")  # sin ventana: se ejecuta también en servidores y tests
import matplotlib.pyplot as plt  # noqa: E402

from cpd.validacion.entrenar import ResultadoEntrenamiento  # noqa: E402
from cpd.validacion.parametros import (  # noqa: E402
    MODELO_REFERENCIA,
    NOMBRES_MODELOS,
    TIPO_ALEATORIA,
    TIPO_ESPACIAL,
    Parametros,
)

#: Numeración de las figuras de ``docs/figuras`` (las de la 01 a la 12 son del análisis).
PREFIJO_FIGURAS = "13_validacion_"
DPI = 130
COLOR_ESPACIAL = "#c0392b"
COLOR_ALEATORIA = "#2980b9"


def _guardar(figura: plt.Figure, destino: Path) -> Path:
    """Guarda la figura en ``destino`` (creando la carpeta) y la cierra."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(destino, dpi=DPI, bbox_inches="tight")
    plt.close(figura)
    return destino


def figura_comparacion_cv(resumen: dict[str, Any], destino: Path) -> Path:
    """Barras de ROC-AUC y PR-AUC agrupados por modelo: partición espacial frente a aleatoria."""
    # La referencia (prevalencia) no tiene métrica agrupada interpretable: sus probabilidades
    # constantes difieren entre folds. Se dibuja como línea horizontal.
    modelos = [m for m in NOMBRES_MODELOS if m != MODELO_REFERENCIA]
    etiquetas = [NOMBRES_MODELOS[m] for m in modelos]
    fig, ejes = plt.subplots(1, 2, figsize=(11, 4.2))
    referencias = {
        "roc_auc": (0.5, "azar (0,5)"),
        "pr_auc": (resumen["prevalencia"], "prevalencia"),
    }
    titulos = {"roc_auc": "ROC-AUC", "pr_auc": "PR-AUC (average precision)"}
    x = np.arange(len(modelos))
    for eje, metrica in zip(ejes, ("roc_auc", "pr_auc"), strict=True):
        for desplazamiento, tipo, color in (
            (-0.2, TIPO_ESPACIAL, COLOR_ESPACIAL),
            (0.2, TIPO_ALEATORIA, COLOR_ALEATORIA),
        ):
            medias = [resumen["modelos"][tipo][m]["agrupado"][metrica]["media"] for m in modelos]
            desvs = [resumen["modelos"][tipo][m]["agrupado"][metrica]["desv"] for m in modelos]
            eje.bar(x + desplazamiento, medias, 0.4, yerr=desvs, capsize=3, color=color, label=tipo)
        valor, nombre = referencias[metrica]
        eje.axhline(valor, color="gray", linestyle="--", linewidth=1, label=nombre)
        eje.set_xticks(x, etiquetas, rotation=20, ha="right")
        eje.set_title(titulos[metrica])
    ejes[0].legend(loc="lower right")
    fig.suptitle(
        "Validación espacial (GroupKFold por comunidad) frente a aleatoria (StratifiedKFold)"
    )
    fig.tight_layout()
    return _guardar(fig, destino)


def figura_curvas_pr(resultado: ResultadoEntrenamiento, prevalencia: float, destino: Path) -> Path:
    """Curvas precisión-recall con las predicciones espaciales fuera de muestra (repetición 0)."""
    fig, eje = plt.subplots(figsize=(6.5, 5))
    for modelo, nombre in NOMBRES_MODELOS.items():
        probabilidad = resultado.cv[(TIPO_ESPACIAL, modelo)].oof[0]
        precision, recall, _ = precision_recall_curve(resultado.y, probabilidad)
        eje.plot(recall, precision, label=nombre)
    eje.axhline(prevalencia, color="gray", linestyle="--", label="prevalencia")
    eje.set_xlabel("Recall")
    eje.set_ylabel("Precisión")
    eje.set_title("Curvas PR, validación espacial (repetición 0)")
    eje.legend()
    return _guardar(fig, destino)


def figura_shap(explicacion: shap.Explanation, parametros: Parametros, destino: Path) -> Path:
    """Beeswarm de SHAP del mejor modelo de árboles reentrenado con todos los datos."""
    plt.figure(figsize=(8, 6))
    shap.plots.beeswarm(explicacion, max_display=parametros.shap_max_variables_figura, show=False)
    figura = plt.gcf()
    figura.suptitle("Importancia de las variables (SHAP)", y=1.0)
    return _guardar(figura, destino)


def figura_contraste(
    y: np.ndarray, probabilidad: np.ndarray, puntuacion: np.ndarray, destino: Path
) -> Path:
    """Rango de probabilidad frente a puntuación (0-100) y puntuación según haya CPD."""
    datos = pd.DataFrame({"y": y, "prob": probabilidad, "puntuacion": puntuacion}).dropna()
    datos["rango_prob"] = datos["prob"].rank(pct=True)
    fig, ejes = plt.subplots(1, 2, figsize=(11, 4.5))
    sin, con = datos[datos["y"] == 0], datos[datos["y"] == 1]
    ejes[0].scatter(
        sin["puntuacion"], sin["rango_prob"], s=4, alpha=0.3, color="gray", label="sin CPD"
    )
    ejes[0].scatter(
        con["puntuacion"], con["rango_prob"], s=22, color=COLOR_ESPACIAL, label="con CPD"
    )
    ejes[0].set(xlabel="Puntuación de viabilidad (0-100)", ylabel="Percentil de probabilidad (ML)")
    ejes[0].legend()
    ejes[1].boxplot([sin["puntuacion"], con["puntuacion"]], tick_labels=["sin CPD", "con CPD"])
    ejes[1].set(ylabel="Puntuación de viabilidad (0-100)", title="Puntuación según haya CPD")
    fig.tight_layout()
    return _guardar(fig, destino)
