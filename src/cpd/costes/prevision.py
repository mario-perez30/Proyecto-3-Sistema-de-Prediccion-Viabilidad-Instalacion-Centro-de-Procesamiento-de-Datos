"""Precio eléctrico para M2: previsión mensual de Mario convertida a precios anuales.

Entrada: ``models/precio/prevision_mensual.csv`` (columnas ``mes, prediccion, inferior,
superior`` en €/MWh), generada por ``cpd.models.precio``. Los tres escenarios son
``prediccion`` (central), ``inferior`` (bajo) y ``superior`` (alto).

Cada **año de operación** es un bloque de 12 meses consecutivos desde el primer mes de la
previsión (con la actual, de nov-2026 a oct-2036, son 10 años completos) y su precio es la
media simple de sus meses. Si la vida útil supera la previsión se mantiene el **último nivel
anual** (no hay tendencia más allá del horizonte). Los meses sueltos finales se ignoran.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from cpd import config

MESES_POR_ANIO = 12
COLUMNAS_PREVISION = ("mes", "prediccion", "inferior", "superior")
ESCENARIOS = {"central": "prediccion", "bajo": "inferior", "alto": "superior"}


def ruta_prevision_por_defecto() -> Path:
    """``models/precio/prevision_mensual.csv`` (previsión versionada de Mario)."""
    return config.MODELS_DIR / "precio" / "prevision_mensual.csv"


def cargar_prevision(ruta: Path | None = None) -> pd.DataFrame:
    """Lee la previsión mensual (``mes`` como fecha, ordenada por mes).

    Lanza ``FileNotFoundError`` si no existe y ``ValueError`` si faltan columnas.
    """
    destino = ruta if ruta is not None else ruta_prevision_por_defecto()
    if not destino.is_file():
        raise FileNotFoundError(f"No existe la previsión de precio eléctrico: {destino}")
    prevision = pd.read_csv(destino, parse_dates=["mes"])
    faltan = [c for c in COLUMNAS_PREVISION if c not in prevision.columns]
    if faltan:
        raise ValueError(f"A la previsión {destino} le faltan columnas: {', '.join(faltan)}")
    return prevision.sort_values("mes").reset_index(drop=True)


def _precios_anuales(prevision: pd.DataFrame, columna: str) -> NDArray[np.float64]:
    """Media de cada bloque de 12 meses de la previsión (ordenada por mes)."""
    valores = prevision.sort_values("mes")[columna].to_numpy(dtype=float)
    anios = len(valores) // MESES_POR_ANIO
    if anios < 1:
        raise ValueError(f"La previsión necesita al menos {MESES_POR_ANIO} meses")
    return valores[: anios * MESES_POR_ANIO].reshape(anios, MESES_POR_ANIO).mean(axis=1)


def precios_por_escenario(
    prevision: pd.DataFrame,
    n_anios: int,
    precio_crisis: float | None = None,
    anios_crisis: int = 0,
) -> dict[str, NDArray[np.float64]]:
    """Vectores de precio (€/MWh) de ``n_anios`` años por escenario: central, bajo y alto.

    Si la vida útil supera la previsión se repite el último año; si es menor, se recorta.
    Con ``precio_crisis`` los primeros ``anios_crisis`` años valen ese precio en los tres
    escenarios (crisis tipo 2022) y el resto no cambia.
    """
    precios = {}
    for nombre, columna in ESCENARIOS.items():
        anuales = _precios_anuales(prevision, columna)
        posiciones = np.minimum(np.arange(n_anios), len(anuales) - 1)
        precios[nombre] = anuales[posiciones]
    if precio_crisis is not None:
        for vector in precios.values():
            vector[:anios_crisis] = precio_crisis
    return precios


def anios_de_la_serie(prevision: pd.DataFrame, n_anios: int) -> NDArray[np.int64]:
    """Año natural en que empieza cada año de operación (el del primer mes de la previsión)."""
    primero = int(prevision["mes"].min().year)
    return np.arange(primero, primero + n_anios)
