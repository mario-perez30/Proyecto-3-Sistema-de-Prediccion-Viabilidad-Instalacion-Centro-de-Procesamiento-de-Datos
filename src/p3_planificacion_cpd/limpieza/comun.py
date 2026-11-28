"""Utilidades compartidas por los módulos de limpieza: validación, último año y vecinos."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

COLUMNA_ANIO = "anio"


def validar_columnas(tabla: pd.DataFrame, requeridas: Iterable[str], nombre: str) -> None:
    """Lanza ValueError si a la tabla le falta alguna columna requerida."""
    faltan = sorted(set(requeridas) - set(tabla.columns))
    if faltan:
        raise ValueError(f"La fuente '{nombre}' no tiene las columnas: {', '.join(faltan)}")


def ultimo_anio_por(tabla: pd.DataFrame, clave: str) -> pd.DataFrame:
    """Conserva una fila por ``clave``: la de año más reciente (columna ``anio``)."""
    ordenada = tabla.sort_values(COLUMNA_ANIO, kind="stable")
    return ordenada.groupby(clave, sort=False).tail(1).reset_index(drop=True)


def vecino_mas_cercano(
    origen: pd.DataFrame, destino: pd.DataFrame, radio_km: float
) -> tuple[np.ndarray, np.ndarray]:
    """Índice (posición en ``destino``) y distancia haversine (km) del punto más cercano.

    Ambas tablas necesitan las columnas ``lat`` y ``lon`` en grados. ``origen`` no puede
    estar vacío y ``destino`` debe tener al menos una fila.
    """
    arbol = BallTree(np.radians(destino[["lat", "lon"]].to_numpy()), metric="haversine")
    distancias, indices = arbol.query(np.radians(origen[["lat", "lon"]].to_numpy()), k=1)
    return indices[:, 0], distancias[:, 0] * radio_km


def media_ponderada(valores: pd.Series, pesos: pd.Series) -> float:
    """Media de ``valores`` ponderada por ``pesos`` (solo donde ambos existen)."""
    pareados = pd.concat([valores.rename("valor"), pesos.rename("peso")], axis=1).dropna()
    if pareados.empty:
        raise ValueError("No hay pares valor-peso válidos para calcular la media ponderada")
    return float(np.average(pareados["valor"], weights=pareados["peso"]))
