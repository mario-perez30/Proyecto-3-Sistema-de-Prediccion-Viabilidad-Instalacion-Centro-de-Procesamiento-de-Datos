"""Corrección de coordenadas de IXP (PeeringDB) y recálculo de ``dist_ixp_km``.

PeeringDB asigna a varios ESpanix las coordenadas de Irueste (66 km de Madrid y 434 km de
Barcelona). Las correcciones se declaran en ``config/limpieza.yaml`` con su fuente. Un IXP cuyo
nombre cita una ciudad y cuyas coordenadas quedan a más de ``umbral_revision_km`` de ella se
lista para revisión, sin corregirlo.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from p3_planificacion_cpd.geo.indicadores import distancia_minima_km
from p3_planificacion_cpd.limpieza.comun import validar_columnas

COLUMNAS_IXP = ["ix_id", "nombre", "ciudad", "lat", "lon"]
COLUMNA_DISTANCIA_IXP = "dist_ixp_km"


def aplicar_correcciones_ixp(
    ixp: pd.DataFrame, correcciones: dict[str, dict[str, Any]]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sustituye las coordenadas de los IXP corregidos.

    Devuelve la tabla corregida y un registro con una fila por corrección (coordenadas antes y
    después, ciudad y fuente). Lanza ValueError si alguna corrección no tiene IXP con ese nombre,
    para no dejar una corrección sin aplicar en silencio.
    """
    validar_columnas(ixp, COLUMNAS_IXP, "ixp")
    nombres = set(ixp["nombre"])
    desconocidos = sorted(set(correcciones) - nombres)
    if desconocidos:
        raise ValueError(f"Correcciones de IXP sin fila en PeeringDB: {', '.join(desconocidos)}")
    corregida = ixp.copy()
    registro: list[dict[str, Any]] = []
    for nombre, correccion in correcciones.items():
        filas = corregida["nombre"] == nombre
        registro.append(
            {
                "nombre": nombre,
                "ciudad": correccion["ciudad"],
                "lat_antes": corregida.loc[filas, "lat"].iloc[0],
                "lon_antes": corregida.loc[filas, "lon"].iloc[0],
                "lat_nueva": correccion["lat"],
                "lon_nueva": correccion["lon"],
                "fuente": correccion["fuente"],
            }
        )
        corregida.loc[filas, "lat"] = correccion["lat"]
        corregida.loc[filas, "lon"] = correccion["lon"]
    return corregida, pd.DataFrame(registro)


def distancia_a_ixp_km(municipios: pd.DataFrame, ixp: pd.DataFrame, radio_km: float) -> np.ndarray:
    """Distancia (km) de cada municipio al IXP con coordenadas más cercano (haversine)."""
    con_coordenadas = ixp.dropna(subset=["lat", "lon"])
    return distancia_minima_km(
        municipios["lat"].to_numpy(),
        municipios["lon"].to_numpy(),
        con_coordenadas["lat"].to_numpy(),
        con_coordenadas["lon"].to_numpy(),
        radio_km,
    )


def ixp_a_revisar(
    ixp: pd.DataFrame, ciudades: pd.DataFrame, umbral_km: float, radio_km: float
) -> pd.DataFrame:
    """IXP cuyo nombre cita una ciudad de ``ciudades`` y están lejos de ella.

    ``ciudades`` tiene ``ciudad``, ``lat`` y ``lon`` (punto de referencia de cada ciudad). Devuelve
    nombre, ciudad y distancia (km) para los casos a revisar.
    """
    filas: list[dict[str, Any]] = []
    con_coordenadas = ixp.dropna(subset=["lat", "lon"])
    for ciudad in ciudades.itertuples(index=False):
        coincidentes = con_coordenadas[
            con_coordenadas["nombre"].str.contains(ciudad.ciudad, case=False, regex=False)
        ]
        if coincidentes.empty:
            continue
        distancias = distancia_minima_km(
            coincidentes["lat"].to_numpy(),
            coincidentes["lon"].to_numpy(),
            np.array([ciudad.lat]),
            np.array([ciudad.lon]),
            radio_km,
        )
        for nombre, distancia in zip(coincidentes["nombre"], distancias, strict=True):
            if distancia > umbral_km:
                filas.append({"nombre": nombre, "ciudad": ciudad.ciudad, "distancia_km": distancia})
    return pd.DataFrame(filas, columns=["nombre", "ciudad", "distancia_km"])
