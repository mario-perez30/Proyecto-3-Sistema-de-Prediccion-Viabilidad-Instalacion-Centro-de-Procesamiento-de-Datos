"""Métricas de error de previsión: MAE, RMSE y MAPE."""

from __future__ import annotations

import numpy as np

PORCENTAJE = 100.0


def _preparar(real: np.ndarray, prevision: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convierte a arrays float y comprueba longitudes iguales y no vacías."""
    real, prevision = np.asarray(real, float), np.asarray(prevision, float)
    if real.shape != prevision.shape:
        raise ValueError(f"Longitudes distintas: {real.shape} y {prevision.shape}")
    if real.size == 0:
        raise ValueError("No hay observaciones para calcular el error")
    return real, prevision


def mae(real: np.ndarray, prevision: np.ndarray) -> float:
    """Error absoluto medio, en las unidades de la serie (EUR/MWh)."""
    real, prevision = _preparar(real, prevision)
    return float(np.mean(np.abs(real - prevision)))


def rmse(real: np.ndarray, prevision: np.ndarray) -> float:
    """Raíz del error cuadrático medio, en las unidades de la serie (EUR/MWh)."""
    real, prevision = _preparar(real, prevision)
    return float(np.sqrt(np.mean((real - prevision) ** 2)))


def mape(real: np.ndarray, prevision: np.ndarray) -> float:
    """Error porcentual absoluto medio (en %). Exige valores reales > 0."""
    real, prevision = _preparar(real, prevision)
    if (real <= 0).any():
        raise ValueError("El MAPE exige valores reales estrictamente positivos")
    return float(PORCENTAJE * np.mean(np.abs(real - prevision) / real))
