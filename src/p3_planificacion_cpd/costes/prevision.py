"""Lectura de la previsión de precio eléctrico de M3 (o precio plano de reserva)."""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.costes.parametros import NOMBRE_CONFIG, SupuestosCostes

COLUMNAS_PREVISION = (
    "anio",
    "precio_central_eur_mwh",
    "precio_bajo_eur_mwh",
    "precio_alto_eur_mwh",
)
ESCENARIOS = {
    "central": "precio_central_eur_mwh",
    "bajo": "precio_bajo_eur_mwh",
    "alto": "precio_alto_eur_mwh",
}


def ruta_prevision_por_defecto() -> Path:
    """`data/gold/<prevision>` según `config/costes.yaml`."""
    return rutas.GOLD / cargar_yaml(NOMBRE_CONFIG)["salida"]["prevision"]


def _precio_plano(supuestos: SupuestosCostes) -> pd.DataFrame:
    plano = supuestos.precio_plano
    return pd.DataFrame(
        {
            "anio": np.arange(plano.anio_inicio, plano.anio_inicio + plano.anios),
            "precio_central_eur_mwh": plano.central,
            "precio_bajo_eur_mwh": plano.bajo,
            "precio_alto_eur_mwh": plano.alto,
        }
    )


def cargar_prevision(supuestos: SupuestosCostes, ruta: Path | None = None) -> pd.DataFrame:
    """Lee el parquet de M3; si no existe, devuelve un precio plano de config y avisa.

    Lanza ValueError si al fichero le faltan columnas del contrato.
    """
    destino = ruta if ruta is not None else ruta_prevision_por_defecto()
    if not destino.is_file():
        warnings.warn(
            f"No existe la previsión de precio de M3 ({destino}): se usa un precio plano de "
            "config/costes.yaml. Los resultados no incluyen la evolución del mercado.",
            UserWarning,
            stacklevel=2,
        )
        return _precio_plano(supuestos)
    prevision = pd.read_parquet(destino)
    faltan = [c for c in COLUMNAS_PREVISION if c not in prevision.columns]
    if faltan:
        raise ValueError(f"A la previsión {destino} le faltan columnas: {', '.join(faltan)}")
    return prevision


def precios_por_escenario(
    prevision: pd.DataFrame,
    n_anios: int,
    precio_crisis: float | None = None,
    anios_crisis: int = 0,
) -> dict[str, NDArray[np.float64]]:
    """Vectores de precio (€/MWh) de `n_anios` años por escenario, ordenados por año.

    Si la vida útil supera la previsión se repite el último año; si es menor, se recorta.
    Con `precio_crisis` los primeros `anios_crisis` años valen ese precio en los tres
    escenarios (escenario de crisis tipo 2022, D175) y el resto no cambia.
    """
    ordenada = prevision.sort_values("anio")
    posiciones = np.minimum(np.arange(n_anios), len(ordenada) - 1)
    precios = {
        nombre: ordenada[columna].to_numpy(dtype=float)[posiciones]
        for nombre, columna in ESCENARIOS.items()
    }
    if precio_crisis is not None:
        for vector in precios.values():
            vector[:anios_crisis] = precio_crisis
    return precios


def anios_de_la_serie(prevision: pd.DataFrame, n_anios: int) -> NDArray[np.int64]:
    """Años naturales de la serie de OPEX; más allá de la previsión se sigue contando."""
    primero = int(prevision["anio"].min())
    return np.arange(primero, primero + n_anios)
