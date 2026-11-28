"""Precios: suelo urbano por provincia (MIVAU) y precio del agua nacional (INE).

Suelo: Ceuta y Melilla no tienen dato; se imputan con el precio de la provincia más cercana
(distancia entre el centroide de los municipios de cada provincia). Se marca con
``precio_suelo_imputado``.

Agua: el INE solo publica un valor nacional. Se usa como aproximación del precio del agua de
cada municipio (no hay precio local).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from p3_planificacion_cpd.limpieza.comun import (
    ultimo_anio_por,
    validar_columnas,
    vecino_mas_cercano,
)

COLUMNAS_SUELO = ["cod_territorial", "nivel", "tipo", "operacion", "eur_m2", "anio"]
COLUMNAS_AGUA = ["ambito", "eur_m3", "anio"]
COLUMNA_SUELO = "precio_suelo_urbano_eur_m2"
COLUMNA_SUELO_IMPUTADO = "precio_suelo_imputado"


def centroides_provincia(municipios: pd.DataFrame) -> pd.DataFrame:
    """Centroide aproximado (media de lon y lat de sus municipios) de cada provincia."""
    return municipios.groupby("cod_provincia", as_index=False)[["lat", "lon"]].mean()


def _precios_con_dato(suelo: pd.DataFrame, cfg: dict[str, Any]) -> pd.Series:
    """Precio del último año por código de provincia, con el filtro de ``cfg``."""
    filtrado = suelo[
        (suelo["nivel"] == cfg["nivel"])
        & (suelo["tipo"] == cfg["tipo"])
        & (suelo["operacion"] == cfg["operacion"])
    ]
    ultimo = ultimo_anio_por(filtrado, "cod_territorial")
    return pd.Series(
        ultimo["eur_m2"].to_numpy(), index=ultimo["cod_territorial"].astype("str").to_numpy()
    )


def precio_suelo_por_provincia(
    suelo: pd.DataFrame, municipios: pd.DataFrame, cfg: dict[str, Any], radio_km: float
) -> pd.DataFrame:
    """Precio del suelo urbano (€/m²) de todas las provincias, con imputación por vecindad.

    ``cfg`` trae ``nivel``, ``tipo`` y ``operacion`` (filtro de la fuente). Devuelve
    ``cod_provincia``, ``precio_suelo_urbano_eur_m2`` y ``precio_suelo_imputado``.
    """
    validar_columnas(suelo, COLUMNAS_SUELO, "suelo_precio")
    con_dato = _precios_con_dato(suelo, cfg)
    centroides = centroides_provincia(municipios)
    tiene_dato = centroides["cod_provincia"].isin(con_dato.index)
    salida = centroides[["cod_provincia"]].copy()
    salida[COLUMNA_SUELO] = salida["cod_provincia"].map(con_dato)
    salida[COLUMNA_SUELO_IMPUTADO] = ~tiene_dato.to_numpy()
    sin_dato = centroides[~tiene_dato].reset_index(drop=True)
    if not sin_dato.empty:
        con_precio = centroides[tiene_dato].reset_index(drop=True)
        vecinos, _ = vecino_mas_cercano(sin_dato, con_precio, radio_km)
        provincia_vecina = con_precio["cod_provincia"].iloc[vecinos].to_numpy()
        precio_vecina = pd.Series(provincia_vecina).map(con_dato).to_numpy()
        salida.loc[~tiene_dato.to_numpy(), COLUMNA_SUELO] = precio_vecina
    return salida.reset_index(drop=True)


def precio_agua_nacional(agua: pd.DataFrame, ambito: str) -> float:
    """Precio del agua (€/m³) del último año para el ámbito indicado (valor único)."""
    validar_columnas(agua, COLUMNAS_AGUA, "agua")
    filtrada = agua[agua["ambito"] == ambito]
    if filtrada.empty:
        raise ValueError(f"No hay precio del agua para el ámbito '{ambito}'")
    return float(filtrada.sort_values("anio")["eur_m3"].iloc[-1])
