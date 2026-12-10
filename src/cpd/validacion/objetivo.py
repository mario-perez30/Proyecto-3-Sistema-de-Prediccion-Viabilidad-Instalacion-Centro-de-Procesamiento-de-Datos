"""Variable objetivo ``hay_cpd``: asigna cada CPD existente (PeeringDB) a un municipio.

PeeringDB da solo un punto (lat, lon) por instalación, así que hay que decidir de qué municipio
es. El criterio, en este orden:

1. **Contorno**: el municipio cuyo polígono contiene el punto (GISCO LAU, el mismo que usa el
   ETL de municipios). Si el punto cae justo en el límite de dos, se queda el primero.
2. **Centroide más cercano**: si ningún contorno contiene el punto (costa, límite simplificado,
   coordenadas geocodificadas a la ciudad), el municipio con el centroide más cercano, siempre
   que esté a menos de ``radio_km``. Si no, el CPD **no se asigna** y se informa.

Sin contornos (no descargados) solo se aplica el segundo criterio, que es menos fiable en los
municipios grandes, cuyo centroide puede quedar lejos del casco urbano.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from cpd import config
from cpd.validacion.parametros import (
    CLAVE,
    COLUMNA_N_CPD,
    ETIQUETA,
    MIN_POSITIVOS,
    RADIO_ASIGNACION_KM,
    RADIO_TIERRA_KM,
)

log = logging.getLogger(__name__)

RUTA_CONTORNOS = config.RAW_DIR / "gisco" / "LAU_RG_01M_2024_4326.geojson"
PAIS = "ES"
METODO_CONTORNO = "contorno"
METODO_CENTROIDE = "centroide"
SIN_ASIGNAR = "sin_asignar"


def cargar_contornos(ruta: Path | None = None):
    """Contornos municipales de España (``codigo_ine`` + geometría) o ``None`` si no existen.

    Lee solo las entidades de España (``CNTR_CODE``) del GeoJSON de GISCO, que contiene toda
    Europa.
    """
    import geopandas as gpd  # import tardío: es la dependencia más pesada del paquete

    ruta = ruta or RUTA_CONTORNOS
    if not ruta.exists():
        log.warning("Sin contornos en %s: los CPD se asignan por centroide", ruta)
        return None
    contornos = gpd.read_file(ruta, where=f"CNTR_CODE = '{PAIS}'", engine="pyogrio")
    desde_gisco = contornos["GISCO_ID"].astype(str).str.split("_").str[-1]
    identificador = (
        contornos["LAU_ID"].fillna(desde_gisco) if "LAU_ID" in contornos else desde_gisco
    )
    contornos[CLAVE] = identificador.astype(str).str.zfill(5)
    return contornos[[CLAVE, "geometry"]].drop_duplicates(CLAVE)


def _por_contorno(existentes: pd.DataFrame, contornos) -> pd.Series:
    """``codigo_ine`` del contorno que contiene cada CPD (NaN si ninguno)."""
    import geopandas as gpd

    puntos = gpd.GeoDataFrame(
        {"posicion": np.arange(len(existentes))},
        geometry=gpd.points_from_xy(existentes["lon"], existentes["lat"], crs=contornos.crs),
    )
    cruce = gpd.sjoin(puntos, contornos[[CLAVE, "geometry"]], predicate="intersects", how="inner")
    cruce = cruce.drop_duplicates("posicion")
    codigos = pd.Series(np.nan, index=range(len(existentes)), dtype=object)
    codigos.loc[cruce["posicion"].to_numpy()] = cruce[CLAVE].to_numpy()
    return codigos


def _por_centroide(
    existentes: pd.DataFrame, municipios: pd.DataFrame, radio_km: float
) -> tuple[pd.Series, pd.Series]:
    """Municipio de centroide más cercano a cada CPD y distancia (km); NaN si supera el radio."""
    arbol = BallTree(
        np.radians(municipios[["lat", "lon"]].to_numpy(dtype=float)), metric="haversine"
    )
    distancia, posicion = arbol.query(
        np.radians(existentes[["lat", "lon"]].to_numpy(dtype=float)), k=1
    )
    distancia_km = distancia[:, 0] * RADIO_TIERRA_KM
    codigos = municipios[CLAVE].to_numpy()[posicion[:, 0]].astype(object)
    codigos[distancia_km > radio_km] = np.nan
    return pd.Series(codigos, index=existentes.index), pd.Series(
        distancia_km, index=existentes.index
    )


def asignar_cpd(
    existentes: pd.DataFrame,
    municipios: pd.DataFrame,
    contornos=None,
    radio_km: float = RADIO_ASIGNACION_KM,
) -> pd.DataFrame:
    """Asigna cada CPD existente a un municipio (contorno primero, centroide cercano después).

    Args:
        existentes: tabla de ``cpd.viabilidad.cpd_existentes()`` (``lat``, ``lon``…); los CPD
            sin coordenadas se descartan.
        municipios: tabla con ``codigo_ine``, ``lat`` y ``lon`` (centroide) de cada municipio.
        contornos: ``GeoDataFrame`` con ``codigo_ine`` y ``geometry`` (WGS84), o ``None``.
        radio_km: distancia máxima al centroide para el criterio de respaldo.

    Returns:
        ``existentes`` con ``codigo_ine`` (NaN si no se pudo asignar), ``metodo_asignacion``
        (``contorno``, ``centroide`` o ``sin_asignar``) y ``dist_centroide_km``.
    """
    con_coordenadas = existentes.dropna(subset=["lat", "lon"])
    if len(con_coordenadas) < len(existentes):
        log.warning("%d CPD sin coordenadas descartados", len(existentes) - len(con_coordenadas))
    resultado = con_coordenadas.reset_index(drop=True).copy()
    municipios = municipios.dropna(subset=["lat", "lon"])
    if resultado.empty:
        return resultado.assign(codigo_ine=None, metodo_asignacion=None, dist_centroide_km=np.nan)
    dentro = (
        _por_contorno(resultado, contornos)
        if contornos is not None
        else pd.Series(np.nan, index=resultado.index, dtype=object)
    )
    cercano, distancia = _por_centroide(resultado, municipios, radio_km)
    resultado[CLAVE] = dentro.fillna(cercano)
    resultado["metodo_asignacion"] = np.where(
        dentro.notna(),
        METODO_CONTORNO,
        np.where(cercano.notna(), METODO_CENTROIDE, SIN_ASIGNAR),
    )
    resultado["dist_centroide_km"] = distancia
    return resultado


def anadir_objetivo(tabla: pd.DataFrame, asignacion: pd.DataFrame) -> pd.DataFrame:
    """Copia de ``tabla`` con ``n_cpd_existentes`` y la etiqueta booleana ``hay_cpd``."""
    cuenta = asignacion[CLAVE].dropna().value_counts()
    salida = tabla.copy()
    salida[COLUMNA_N_CPD] = salida[CLAVE].map(cuenta).fillna(0).astype(int)
    salida[ETIQUETA] = salida[COLUMNA_N_CPD] > 0
    if int(salida[ETIQUETA].sum()) < MIN_POSITIVOS:
        raise ValueError(
            f"Solo {int(salida[ETIQUETA].sum())} municipios con CPD (mínimo {MIN_POSITIVOS}): "
            "no se puede validar un clasificador"
        )
    return salida


def resumen_asignacion(asignacion: pd.DataFrame) -> dict[str, int]:
    """Cuántos CPD se asignaron por cada criterio y cuántos municipios distintos reciben alguno."""
    por_metodo = asignacion["metodo_asignacion"].value_counts()
    return {
        "cpd": len(asignacion),
        "por_contorno": int(por_metodo.get(METODO_CONTORNO, 0)),
        "por_centroide": int(por_metodo.get(METODO_CENTROIDE, 0)),
        "sin_asignar": int(por_metodo.get(SIN_ASIGNAR, 0)),
        "municipios_con_cpd": int(asignacion[CLAVE].nunique()),
    }
