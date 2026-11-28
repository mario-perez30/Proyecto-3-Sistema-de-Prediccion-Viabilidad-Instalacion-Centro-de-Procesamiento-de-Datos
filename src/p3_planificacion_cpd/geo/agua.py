"""Estrés hídrico de WRI Aqueduct 4.0 asignado a cada municipio.

Cada municipio recibe el valor de la subcuenca donde cae su punto representativo. Si esa
subcuenca no tiene dato (-9999) o el punto no cae en ninguna, se usa la subcuenca válida
más cercana (distancia en un CRS métrico) y se marca ``estres_hidrico_imputado``.
"""

from __future__ import annotations

import warnings
from typing import Any

import geopandas as gpd
import pandas as pd
import pyogrio
from shapely.validation import make_valid

COLUMNAS_SALIDA = [
    "cod_ine",
    "estres_hidrico_score",
    "estres_hidrico_cat",
    "estres_hidrico_label",
    "estres_hidrico_imputado",
    "estres_hidrico_2050",
]


def leer_subcuencas(
    ruta_gdb: str, capa: str, bbox: tuple[float, float, float, float], columnas: list[str]
) -> gpd.GeoDataFrame:
    """Lee una capa del GDB filtrando por ``bbox`` (minx, miny, maxx, maxy) en EPSG:4326."""
    with warnings.catch_warnings():
        # GDAL avisa de polígonos con más de 100 partes; solo informa de lentitud.
        warnings.simplefilter("ignore", RuntimeWarning)
        return pyogrio.read_dataframe(ruta_gdb, layer=capa, bbox=bbox, columns=columnas)


def leer_atributos_futuros(
    ruta_gdb: str, capa: str, bbox: tuple[float, float, float, float], columnas: list[str]
) -> pd.DataFrame:
    """Lee solo los atributos (sin geometría) de la capa de escenarios futuros."""
    return pyogrio.read_dataframe(
        ruta_gdb, layer=capa, bbox=bbox, columns=columnas, read_geometry=False
    )


def _es_nulo(valores: pd.Series, nulo: float) -> pd.Series:
    """Marca como nulos los NaN y los centinelas ±``nulo`` de Aqueduct (-9999 o 9999)."""
    numerico = pd.to_numeric(valores, errors="coerce")
    return numerico.isna() | (numerico.abs() == abs(nulo))


def preparar_subcuencas(
    subcuencas: gpd.GeoDataFrame, pais_iso3: str, nulo: float
) -> gpd.GeoDataFrame:
    """Filtra por país, repara geometrías y añade la columna booleana ``valida``."""
    salida = subcuencas[subcuencas["gid_0"] == pais_iso3].copy()
    invalidas = ~salida.geometry.is_valid
    if invalidas.any():
        salida.loc[invalidas, salida.geometry.name] = salida.geometry[invalidas].apply(make_valid)
    salida["valida"] = ~_es_nulo(salida["bws_score"], nulo)
    return salida.reset_index(drop=True)


def asignar_subcuenca(
    puntos: gpd.GeoSeries, subcuencas: gpd.GeoDataFrame, crs_metrico: str
) -> gpd.GeoDataFrame:
    """Subcuenca asignada a cada punto (índice de ``puntos``) y si fue imputada.

    ``subcuencas`` necesita la columna booleana ``valida``. Devuelve un GeoDataFrame con el
    índice de ``puntos`` y las columnas de ``subcuencas`` más ``imputado``.
    """
    marcas = gpd.GeoDataFrame(geometry=puntos)
    cruce = gpd.sjoin(marcas, subcuencas, how="left", predicate="intersects")
    cruce["_valida"] = cruce["valida"].fillna(False).astype(bool)
    # Si un punto toca varias subcuencas (frontera) se prefiere una con dato.
    cruce = cruce.sort_values("_valida", ascending=False, kind="stable")
    elegida = cruce[~cruce.index.duplicated(keep="first")].sort_index()
    ok = elegida["_valida"]
    columnas = [c for c in subcuencas.columns if c != subcuencas.geometry.name]
    resultado = elegida[columnas].copy()
    resultado["imputado"] = ~ok
    if (~ok).any():
        validas = subcuencas[subcuencas["valida"]][[*columnas, subcuencas.geometry.name]]
        pendientes = marcas.loc[~ok.to_numpy()].to_crs(crs_metrico)
        cercana = gpd.sjoin_nearest(pendientes, validas.to_crs(crs_metrico), how="left")
        cercana = cercana[~cercana.index.duplicated(keep="first")]
        for col in columnas:
            resultado.loc[cercana.index, col] = cercana[col]
    return resultado


def calcular_estres_hidrico(
    puntos: gpd.GeoSeries,
    subcuencas: gpd.GeoDataFrame,
    futuro: pd.DataFrame,
    cfg: dict[str, Any],
    crs_metrico: str,
) -> pd.DataFrame:
    """Tabla ``cod_ine`` + estrés hídrico actual, categoría, imputación y escenario 2050.

    ``puntos`` está indexado por ``cod_ine``. ``futuro`` trae ``pfaf_id`` y el campo
    ``cfg['campo_futuro']`` (puntuación 0-5 de estrés hídrico en 2050, escenario
    business-as-usual); se une por ``pfaf_id`` de la subcuenca asignada.
    """
    nulo = cfg["valor_nulo"]
    base = preparar_subcuencas(subcuencas, cfg["pais_iso3"], nulo)
    asignada = asignar_subcuenca(puntos, base, crs_metrico)
    campo = cfg["campo_futuro"]
    futuro_por_cuenca = (
        futuro.assign(
            _valor=pd.to_numeric(futuro[campo], errors="coerce").mask(_es_nulo(futuro[campo], nulo))
        )
        .drop_duplicates("pfaf_id")
        .set_index("pfaf_id")["_valor"]
    )
    salida = pd.DataFrame(index=puntos.index)
    salida["estres_hidrico_score"] = pd.to_numeric(asignada["bws_score"]).astype(float)
    salida["estres_hidrico_cat"] = pd.to_numeric(asignada["bws_cat"]).astype("Int64")
    salida["estres_hidrico_label"] = asignada["bws_label"].astype("string")
    salida["estres_hidrico_imputado"] = asignada["imputado"].astype(bool)
    salida["estres_hidrico_2050"] = pd.to_numeric(asignada["pfaf_id"]).map(futuro_por_cuenca)
    salida["estres_hidrico_2050"] = salida["estres_hidrico_2050"].astype(float)
    salida.index.name = "cod_ine"
    return salida.reset_index()[COLUMNAS_SALIDA]
