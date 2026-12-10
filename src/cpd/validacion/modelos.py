"""Pipelines de los modelos y particiones de la validación cruzada."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import numpy as np
from sklearn.base import ClassifierMixin
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from cpd.validacion.parametros import (
    NOMBRES_MODELOS,
    TIPO_ALEATORIA,
    TIPO_ESPACIAL,
    Parametros,
)

CLASIFICADORES: dict[str, type[ClassifierMixin]] = {
    "dummy": DummyClassifier,
    "logistica": LogisticRegression,
    "random_forest": RandomForestClassifier,
    "hist_gradient_boosting": HistGradientBoostingClassifier,
}
#: Solo la logística es sensible a la escala de las variables.
MODELOS_CON_ESCALADO = frozenset({"logistica"})
#: Solo hay NaN en unas pocas variables (p. ej. crecimiento): la mediana basta.
ESTRATEGIA_IMPUTACION = "median"


def hiperparametros(nombre: str, parametros: Parametros) -> dict[str, Any]:
    """Hiperparámetros fijos de cada modelo (sin búsqueda: ver ``Parametros``)."""
    if nombre == "dummy":
        return {"strategy": "prior"}
    if nombre == "logistica":
        return {"C": 1.0, "max_iter": 2000, "class_weight": "balanced"}
    if nombre == "random_forest":
        return {
            "n_estimators": parametros.n_arboles,
            "min_samples_leaf": 5,
            "max_features": "sqrt",
            "class_weight": "balanced_subsample",
            "n_jobs": parametros.n_jobs,
        }
    if nombre == "hist_gradient_boosting":
        return {
            "max_iter": parametros.iteraciones_hgb,
            "learning_rate": 0.05,
            "max_depth": 3,
            "min_samples_leaf": 20,
            "l2_regularization": 1.0,
            "class_weight": "balanced",
            "early_stopping": False,
        }
    raise ValueError(f"Modelo desconocido '{nombre}'. Disponibles: {sorted(CLASIFICADORES)}")


def construir_pipeline(nombre: str, parametros: Parametros) -> Pipeline:
    """Pipeline del modelo ``nombre``: imputación (+ escalado si procede) + clasificador.

    Todo el preprocesado vive dentro del Pipeline, así que se reajusta en cada fold y no filtra
    información del conjunto de prueba. La semilla se inyecta en el clasificador.
    """
    if nombre not in CLASIFICADORES:
        raise ValueError(f"Modelo desconocido '{nombre}'. Disponibles: {sorted(CLASIFICADORES)}")
    pasos: list[tuple[str, Any]] = [("imputador", SimpleImputer(strategy=ESTRATEGIA_IMPUTACION))]
    if nombre in MODELOS_CON_ESCALADO:
        pasos.append(("escalador", StandardScaler()))
    clasificador = CLASIFICADORES[nombre](
        random_state=parametros.semilla, **hiperparametros(nombre, parametros)
    )
    pasos.append(("clasificador", clasificador))
    return Pipeline(pasos)


def nombres_modelos() -> list[str]:
    """Modelos comparados, referencia primero."""
    return list(NOMBRES_MODELOS)


def dividir(
    tipo: str, y: np.ndarray, grupos: np.ndarray, n_splits: int, semilla: int
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Pares (índices de entrenamiento, de prueba) de la partición ``tipo``.

    - ``espacial``: ``GroupKFold`` por grupo (comunidad autónoma). Ninguna comunidad aparece a la
      vez en entrenamiento y prueba, de modo que los municipios vecinos no se filtran.
    - ``aleatoria``: ``StratifiedKFold`` por etiqueta, que ignora la geografía.

    La misma semilla da las mismas particiones.
    """
    marcador = np.zeros(len(y))
    if tipo == TIPO_ESPACIAL:
        yield from GroupKFold(n_splits=n_splits, shuffle=True, random_state=semilla).split(
            marcador, y, groups=grupos
        )
    elif tipo == TIPO_ALEATORIA:
        yield from StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=semilla).split(
            marcador, y
        )
    else:
        raise ValueError(f"Tipo de partición desconocido '{tipo}': use 'espacial' o 'aleatoria'")
