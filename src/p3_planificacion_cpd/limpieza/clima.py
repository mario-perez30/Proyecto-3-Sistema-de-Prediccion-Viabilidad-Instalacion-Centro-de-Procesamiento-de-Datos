"""Clima por municipio a partir de las estaciones AEMET.

Cada municipio toma la estación con dato de temperatura más cercana (haversine sobre su punto
representativo). ``temp_media_anual`` y ``temp_max_abs`` se corrigen por diferencia de altitud
con un gradiente vertical solo si el municipio tiene altitud; si no, no se corrigen (hoy no hay
altitud municipal en el proyecto). ``dias_calor`` no se corrige.

Estado: la tabla tabular por estación (``aemet_clima``) aún no existe. Mientras falte, el punto
de entrada deja las columnas de clima a NaN y marca ``clima_pendiente`` en el informe.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from p3_planificacion_cpd.limpieza.comun import validar_columnas, vecino_mas_cercano

COLUMNAS_CLIMA_MUNICIPIO = ["temp_media_anual", "temp_max_abs", "dias_calor"]
COLUMNAS_CORREGIBLES = ["temp_media_anual", "temp_max_abs"]
COLUMNA_ESTACION = "estacion_aemet_cod"
COLUMNA_DISTANCIA = "dist_estacion_km"


def estaciones_con_dato(
    clima: pd.DataFrame, inventario: pd.DataFrame, cfg: dict[str, Any]
) -> pd.DataFrame:
    """Estaciones con temperatura media informada y coordenadas válidas.

    Devuelve ``indicativo``, ``lat``, ``lon``, ``altitud_estacion_m`` y las columnas de clima.
    """
    validar_columnas(clima, cfg["columnas_fichero"], "aemet_clima")
    validar_columnas(inventario, cfg["columnas_inventario"], "aemet_inventario")
    coordenadas = inventario.rename(
        columns={
            "latitud_dec": "lat",
            "longitud_dec": "lon",
            "altitud_m": "altitud_estacion_m",
        }
    )[["indicativo", "lat", "lon", "altitud_estacion_m"]]
    cruzada = clima[cfg["columnas_fichero"]].merge(coordenadas, on="indicativo", how="inner")
    return cruzada.dropna(subset=["temp_media_anual", "lat", "lon"]).reset_index(drop=True)


def corregir_temperatura(
    temperatura: pd.Series,
    altitud_estacion_m: pd.Series,
    altitud_municipio_m: pd.Series,
    gradiente_c_por_m: float,
) -> pd.Series:
    """Temperatura trasladada a la altitud del municipio con un gradiente lineal.

    ``T_muni = T_est + gradiente · (alt_muni - alt_est)``. Si falta la altitud del municipio, la
    temperatura queda sin corregir.
    """
    delta = gradiente_c_por_m * (altitud_municipio_m - altitud_estacion_m)
    return temperatura + delta.fillna(0.0)


def clima_por_municipio(
    municipios: pd.DataFrame,
    estaciones: pd.DataFrame,
    cfg: dict[str, Any],
    radio_km: float,
) -> pd.DataFrame:
    """Clima de cada municipio desde su estación con dato más cercana.

    ``municipios`` necesita ``cod_ine``, ``lat`` y ``lon``; si trae la columna de altitud
    municipal (``cfg["columna_altitud_municipio"]``), se aplica la corrección por altitud.
    """
    if estaciones.empty:
        raise ValueError("No hay estaciones AEMET con temperatura y coordenadas")
    indices, distancias = vecino_mas_cercano(municipios, estaciones, radio_km)
    salida = pd.DataFrame(
        {
            "cod_ine": municipios["cod_ine"].to_numpy(),
            COLUMNA_ESTACION: estaciones["indicativo"].to_numpy()[indices],
            COLUMNA_DISTANCIA: distancias,
        }
    )
    for columna in COLUMNAS_CLIMA_MUNICIPIO:
        salida[columna] = estaciones[columna].to_numpy()[indices]
    columna_altitud = cfg["columna_altitud_municipio"]
    if columna_altitud in municipios.columns:
        altitud_estacion = estaciones["altitud_estacion_m"].to_numpy()[indices]
        for columna in COLUMNAS_CORREGIBLES:
            salida[columna] = corregir_temperatura(
                salida[columna],
                pd.Series(altitud_estacion),
                municipios[columna_altitud].reset_index(drop=True),
                cfg["gradiente_temp_c_por_m"],
            ).to_numpy()
    return salida


def clima_pendiente_nan(codigos: pd.Series) -> pd.DataFrame:
    """Columnas de clima a NaN para los municipios, mientras no llegue la fuente AEMET."""
    columnas: dict[str, Any] = {"cod_ine": codigos.to_numpy(), COLUMNA_ESTACION: None}
    columnas[COLUMNA_DISTANCIA] = np.nan
    for columna in COLUMNAS_CLIMA_MUNICIPIO:
        columnas[columna] = np.nan
    return pd.DataFrame(columnas)
