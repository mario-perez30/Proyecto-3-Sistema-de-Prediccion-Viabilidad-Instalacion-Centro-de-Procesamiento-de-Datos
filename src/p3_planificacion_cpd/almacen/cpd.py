"""CPD existentes (PeeringDB) con el código INE del municipio que las contiene.

La capa geo calcula solo el recuento por municipio (``n_cpd_existentes``) y no guarda la
asignación instalación a instalación. Aquí se hace el mismo cruce (punto en polígono, misma
regla de desempate) y se comprueba que el recuento coincide con el ya calculado en silver.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

COLUMNA_ID = "id"
COLUMNA_CLAVE = "cod_ine"
COLUMNA_CUENTA = "n_cpd_existentes"
COLUMNAS_PUNTO = ["lat", "lon"]
MAXIMO_DIFERENCIAS_EN_ERROR = 10


def leer_municipios_geo(ruta: Path) -> gpd.GeoDataFrame:
    """Municipios de silver/geo con ``cod_ine`` y su geometría (poligonal, WGS84)."""
    return gpd.read_parquet(ruta, columns=[COLUMNA_CLAVE, "geometry"])


def asignar_cod_ine(facilities: pd.DataFrame, municipios: gpd.GeoDataFrame) -> pd.DataFrame:
    """Devuelve ``facilities`` (mismo orden y filas) con la columna ``cod_ine`` añadida.

    ``cod_ine`` es nulo si la instalación no tiene coordenadas o cae fuera de todos los
    polígonos. Si cae en el límite de dos municipios, gana el primero (como en geo).
    """
    con_punto = facilities.dropna(subset=COLUMNAS_PUNTO)
    puntos = gpd.GeoDataFrame(
        {COLUMNA_ID: con_punto[COLUMNA_ID].to_numpy()},
        geometry=gpd.points_from_xy(con_punto["lon"], con_punto["lat"], crs=municipios.crs),
    )
    cruce = gpd.sjoin(
        puntos, municipios[[COLUMNA_CLAVE, "geometry"]], predicate="intersects", how="inner"
    )
    cruce = cruce[~cruce[COLUMNA_ID].duplicated(keep="first")]
    cod_por_id = pd.Series(cruce[COLUMNA_CLAVE].to_numpy(), index=cruce[COLUMNA_ID].to_numpy())
    cod_ine = facilities[COLUMNA_ID].map(cod_por_id).astype(object)
    return facilities.assign(**{COLUMNA_CLAVE: cod_ine.where(cod_ine.notna(), None)})


def verificar_contra_silver(asignadas: pd.DataFrame, indicadores: pd.DataFrame) -> None:
    """Falla si el recuento por municipio no coincide con ``n_cpd_existentes`` de silver.

    ``indicadores`` tiene las columnas ``cod_ine`` y ``n_cpd_existentes`` (una fila por municipio).
    """
    recuento = asignadas[COLUMNA_CLAVE].value_counts()
    esperado = indicadores.set_index(COLUMNA_CLAVE)[COLUMNA_CUENTA].astype(int)
    obtenido = pd.Series(esperado.index.map(recuento).fillna(0).astype(int), index=esperado.index)
    distintos = esperado.index[(obtenido != esperado).to_numpy()]
    if len(distintos):
        ejemplos = ", ".join(distintos[:MAXIMO_DIFERENCIAS_EN_ERROR])
        raise ValueError(
            f"El recuento de CPD por municipio no coincide con silver en {len(distintos)} "
            f"municipios (p. ej. {ejemplos})"
        )
