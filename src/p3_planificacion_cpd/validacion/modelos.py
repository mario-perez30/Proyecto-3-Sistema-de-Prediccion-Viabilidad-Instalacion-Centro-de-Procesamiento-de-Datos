"""Pipelines de los modelos de M4: imputación (y escalado si procede) + clasificador."""

from typing import Any

from sklearn.base import ClassifierMixin
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CLASIFICADORES: dict[str, type[ClassifierMixin]] = {
    "dummy": DummyClassifier,
    "logistica": LogisticRegression,
    "random_forest": RandomForestClassifier,
    "hist_gradient_boosting": HistGradientBoostingClassifier,
}


def construir_pipeline(nombre: str, cfg: dict[str, Any], semilla: int) -> Pipeline:
    """Construye el Pipeline del modelo `nombre` con los hiperparámetros de la configuración.

    Todo el preprocesado vive dentro del Pipeline, así que se reajusta en cada fold y no
    filtra información del conjunto de prueba. La semilla se inyecta en el clasificador.
    """
    if nombre not in CLASIFICADORES:
        raise ValueError(f"Modelo desconocido '{nombre}'. Disponibles: {sorted(CLASIFICADORES)}")
    if nombre not in cfg["modelos"]:
        raise ValueError(f"El modelo '{nombre}' no está en config/validacion.yaml")
    espec = cfg["modelos"][nombre]
    pasos: list[tuple[str, Any]] = [
        ("imputador", SimpleImputer(strategy=cfg["preprocesado"]["imputacion"]))
    ]
    if espec["escalar"]:
        pasos.append(("escalador", StandardScaler()))
    clasificador = CLASIFICADORES[nombre](random_state=semilla, **espec["hiperparametros"])
    pasos.append(("clasificador", clasificador))
    return Pipeline(pasos)


def nombres_modelos(cfg: dict[str, Any]) -> list[str]:
    """Modelos de la configuración, en el orden del YAML."""
    return list(cfg["modelos"])
