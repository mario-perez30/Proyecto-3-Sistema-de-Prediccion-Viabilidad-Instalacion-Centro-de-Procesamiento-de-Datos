"""Riesgo hídrico de cada municipio (WRI Aqueduct 4.0).

Un CPD con refrigeración por agua consume mucha: conviene evitar las cuencas donde la demanda se
acerca a la disponibilidad y donde el suministro es poco fiable. La fuente es **WRI Aqueduct
4.0** (licencia CC BY 4.0), cuyo ZIP global trae una base de datos geográfica (GDB) con las
subcuencas de todo el mundo:

* ``baseline_annual``: estrés hídrico actual (``bws_raw``: extracciones / recurso renovable;
  ``bws_score`` 0-5 y categoría ``bws_cat`` 0-4), riesgo de sequía (``drr_score``) y
  variabilidad interanual (``iav_score``) y estacional (``sev_score``) del recurso, 0-5.
* ``future_annual``: estrés en 2050, escenario «business as usual» (``bau50_ws_x_r`` ratio y
  ``bau50_ws_x_s`` puntuación).

**Índice de estrés sin tope.** ``bws_score`` se satura en 5 a partir de un ratio de 1,6 (el 160 %
del recurso): 1.783 municipios empatan en el máximo, de Madrid (ratio 3,0) a Murcia (7,6), y la
puntuación los trataba a todos como «el peor». ``estres_hidrico_indice`` aplica la misma escala
logarítmica de Aqueduct sin el tope: ``1 + log2(ratio / 0,1)`` (1 = 10 %, 2 = 20 %, 3 = 40 %,
4 = 80 %, 5 = 160 %, 6 = 320 %…), así que sigue distinguiendo dentro de «extremadamente alto».

Cada municipio recibe el valor de la subcuenca donde cae su punto (``lat``/``lon`` de
``municipios.parquet``, el centroide GISCO). Si esa subcuenca no tiene dato (-9999) o el punto no
cae en ninguna, se usa la subcuenca válida **más cercana** (distancia en EPSG:3035, métrico) y se
marca ``estres_hidrico_imputado``.

El ZIP se guarda en ``data/raw/agua`` y no se vuelve a descargar. Genera
``data/processed/agua_municipios.parquet``.
"""

from __future__ import annotations

import logging
import warnings
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from shapely.validation import make_valid

from cpd import config
from cpd.etl.descargas import descargar_fichero, guardar_meta

log = logging.getLogger(__name__)

URL_AQUEDUCT = "https://files.wri.org/aqueduct/aqueduct-4-0-water-risk-data.zip"
NOMBRE_ZIP = "aqueduct-4-0-water-risk-data.zip"
LICENCIA = "CC BY 4.0 (World Resources Institute, Aqueduct 4.0)"
DESCRIPCION = (
    "WRI Aqueduct 4.0 (publicado 2023-07): estrés hídrico por subcuenca, línea base y "
    "escenarios futuros. El ZIP contiene la GDB global."
)
#: GDB dentro del ZIP y capas que se leen.
GDB_INTERNO = "Aqueduct40_waterrisk_download_Y2023M07D05/GDB/Aq40_Y2023D07M05.gdb"
CAPA_ACTUAL = "baseline_annual"
CAPA_FUTURA = "future_annual"
PAIS_ISO3 = "ESP"
VALOR_NULO = -9999  # centinela de Aqueduct para «sin dato» (se admite también +9999)
#: Margen (grados) alrededor de los municipios al filtrar la GDB por recuadro.
BBOX_MARGEN_GRADOS = 0.5
#: Campos del escenario futuro: estrés hídrico 2050, business-as-usual (puntuación 0-5 y ratio).
CAMPO_FUTURO = "bau50_ws_x_s"
CAMPO_FUTURO_RATIO = "bau50_ws_x_r"
#: Escala logarítmica de Aqueduct: índice 1 con un ratio del 10 %, +1 cada vez que se duplica.
RATIO_INDICE_UNO = 0.1
#: Ratio por debajo del cual el índice vale 0 (5 %: estrés despreciable).
RATIO_MINIMO = 0.05
#: Indicadores de la línea base (puntuación 0-5 de Aqueduct) -> columna de salida.
INDICADORES_RIESGO = {
    "drr_score": "riesgo_sequia",
    "iav_score": "variabilidad_interanual",
    "sev_score": "variabilidad_estacional",
}
#: LAEA Europa: CRS métrico para buscar la subcuenca válida más cercana.
CRS_METRICO = "EPSG:3035"
CRS_GEOGRAFICO = "EPSG:4326"
COLUMNAS_ACTUAL = ["gid_0", "pfaf_id", "bws_raw", "bws_score", "bws_cat", *INDICADORES_RIESGO]
COLUMNAS_SALIDA = [
    "codigo_ine",
    "estres_hidrico_score",
    "estres_hidrico_2050",
    "estres_hidrico_cat",
    "estres_hidrico_imputado",
    "estres_hidrico_ratio",
    "estres_hidrico_indice",
    "estres_hidrico_2050_ratio",
    "estres_hidrico_2050_indice",
    *INDICADORES_RIESGO.values(),
]


def ruta_zip() -> Path:
    """ZIP de Aqueduct en la zona bruta."""
    return config.RAW_DIR / "agua" / NOMBRE_ZIP


def descargar(destino: Path | None = None) -> Path:
    """Descarga el ZIP de Aqueduct 4.0 a ``data/raw/agua`` (idempotente) y escribe ``_meta.json``."""
    destino = destino or ruta_zip()
    if destino.exists():
        return destino
    descargar_fichero(URL_AQUEDUCT, destino)
    guardar_meta(
        destino.parent,
        fuente="agua",
        url=URL_AQUEDUCT,
        licencia=LICENCIA,
        descripcion=DESCRIPCION,
    )
    return destino


def ruta_gdb(zip_aqueduct: Path) -> str:
    """Ruta GDAL de la GDB dentro del ZIP (``/vsizip/``), sin descomprimir nada en disco."""
    return f"/vsizip/{zip_aqueduct.as_posix()}/{GDB_INTERNO}"


def leer_subcuencas(
    gdb: str, bbox: tuple[float, float, float, float], capa: str = CAPA_ACTUAL
) -> gpd.GeoDataFrame:
    """Lee una capa de la GDB filtrando por ``bbox`` (minx, miny, maxx, maxy) en EPSG:4326."""
    with warnings.catch_warnings():
        # GDAL avisa de polígonos con más de 100 partes; solo informa de lentitud.
        warnings.simplefilter("ignore", RuntimeWarning)
        return pyogrio.read_dataframe(gdb, layer=capa, bbox=bbox, columns=COLUMNAS_ACTUAL)


def leer_atributos_futuros(
    gdb: str, bbox: tuple[float, float, float, float], capa: str = CAPA_FUTURA
) -> pd.DataFrame:
    """Lee solo los atributos (sin geometría) de la capa de escenarios futuros."""
    return pyogrio.read_dataframe(
        gdb,
        layer=capa,
        bbox=bbox,
        columns=["pfaf_id", CAMPO_FUTURO, CAMPO_FUTURO_RATIO],
        read_geometry=False,
    )


def _es_nulo(valores: pd.Series, nulo: float = VALOR_NULO) -> pd.Series:
    """Marca como nulos los NaN y los centinelas ±``nulo`` de Aqueduct (-9999 o 9999)."""
    numerico = pd.to_numeric(valores, errors="coerce")
    return numerico.isna() | (numerico.abs() == abs(nulo))


def _numerico(valores: pd.Series) -> pd.Series:
    """Valores de Aqueduct como ``float`` con los centinelas convertidos en NaN."""
    return pd.to_numeric(valores, errors="coerce").mask(_es_nulo(valores)).astype(float)


def indice_estres(ratio: pd.Series) -> pd.Series:
    """Índice de estrés sin tope: ``1 + log2(ratio / 0,1)``, 0 por debajo de un ratio del 5 %.

    Coincide con ``bws_score`` de Aqueduct en su tramo logarítmico (1 = 10 %, 4 = 80 %) pero no se
    satura en 5: un ratio de 3,0 da 5,9 y uno de 7,6 da 7,2.
    """
    acotado = ratio.clip(lower=RATIO_MINIMO)
    indice = 1 + np.log2(acotado / RATIO_INDICE_UNO)
    return indice.clip(lower=0.0).where(ratio.notna())


def preparar_subcuencas(
    subcuencas: gpd.GeoDataFrame, pais_iso3: str = PAIS_ISO3, nulo: float = VALOR_NULO
) -> gpd.GeoDataFrame:
    """Filtra por país, repara geometrías y añade la columna booleana ``valida``."""
    salida = subcuencas[subcuencas["gid_0"] == pais_iso3].copy()
    invalidas = ~salida.geometry.is_valid
    if invalidas.any():
        salida.loc[invalidas, salida.geometry.name] = salida.geometry[invalidas].apply(make_valid)
    salida["valida"] = ~_es_nulo(salida["bws_score"], nulo)
    return salida.reset_index(drop=True)


def asignar_subcuenca(
    puntos: gpd.GeoSeries, subcuencas: gpd.GeoDataFrame, crs_metrico: str = CRS_METRICO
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
    puntos: gpd.GeoSeries, subcuencas: gpd.GeoDataFrame, futuro: pd.DataFrame
) -> pd.DataFrame:
    """Tabla ``codigo_ine`` + estrés hídrico actual, 2050, categoría e imputación.

    ``puntos`` está indexado por ``codigo_ine`` (EPSG:4326). ``futuro`` trae ``pfaf_id`` y el
    campo ``CAMPO_FUTURO``; se une por ``pfaf_id`` de la subcuenca asignada.
    """
    base = preparar_subcuencas(subcuencas)
    asignada = asignar_subcuenca(puntos, base)
    futuro_por_cuenca = futuro.drop_duplicates("pfaf_id").set_index("pfaf_id")
    cuenca = pd.to_numeric(asignada["pfaf_id"])
    salida = pd.DataFrame(index=puntos.index)
    salida["estres_hidrico_score"] = pd.to_numeric(asignada["bws_score"]).astype(float)
    salida["estres_hidrico_2050"] = cuenca.map(_numerico(futuro_por_cuenca[CAMPO_FUTURO]))
    salida["estres_hidrico_cat"] = pd.to_numeric(asignada["bws_cat"]).astype("Int64")
    salida["estres_hidrico_imputado"] = asignada["imputado"].astype(bool)
    vacia = pd.Series(float("nan"), index=salida.index)
    # Los campos nuevos pueden faltar en una GDB recortada: quedan sin dato (nota neutra).
    salida["estres_hidrico_ratio"] = (
        _numerico(asignada["bws_raw"]) if "bws_raw" in asignada else vacia
    )
    salida["estres_hidrico_indice"] = indice_estres(salida["estres_hidrico_ratio"])
    salida["estres_hidrico_2050_ratio"] = (
        cuenca.map(_numerico(futuro_por_cuenca[CAMPO_FUTURO_RATIO])).astype(float)
        if CAMPO_FUTURO_RATIO in futuro_por_cuenca
        else vacia
    )
    salida["estres_hidrico_2050_indice"] = indice_estres(salida["estres_hidrico_2050_ratio"])
    for campo, columna in INDICADORES_RIESGO.items():
        salida[columna] = _numerico(asignada[campo]) if campo in asignada else vacia
    salida.index.name = "codigo_ine"
    return salida.reset_index()[COLUMNAS_SALIDA]


@dataclass
class ResumenAgua:
    """Cifras del estrés hídrico para imprimir en la CLI."""

    municipios: int
    imputados: int
    sin_dato: int
    score_mediano: float
    score_2050_mediano: float

    @property
    def correcto(self) -> bool:
        """Todos los municipios tienen estrés hídrico actual."""
        return self.sin_dato == 0


def ejecutar() -> ResumenAgua:
    """Descarga Aqueduct (si falta), asigna la subcuenca a cada municipio y escribe el parquet.

    Escribe ``data/processed/agua_municipios.parquet`` con una fila por municipio de
    ``municipios.parquet`` (``codigo_ine, estres_hidrico_score, estres_hidrico_2050,
    estres_hidrico_cat, estres_hidrico_imputado``).
    """
    config.asegurar_directorios()
    gdb = ruta_gdb(descargar())
    municipios = pd.read_parquet(
        config.PROCESSED_DIR / "municipios.parquet", columns=["codigo_ine", "lat", "lon"]
    )
    puntos = gpd.GeoSeries(
        gpd.points_from_xy(municipios["lon"], municipios["lat"]),
        index=municipios["codigo_ine"].to_numpy(),
        crs=CRS_GEOGRAFICO,
    )
    minx, miny, maxx, maxy = puntos.total_bounds
    bbox = (
        minx - BBOX_MARGEN_GRADOS,
        miny - BBOX_MARGEN_GRADOS,
        maxx + BBOX_MARGEN_GRADOS,
        maxy + BBOX_MARGEN_GRADOS,
    )
    tabla = calcular_estres_hidrico(
        puntos, leer_subcuencas(gdb, bbox), leer_atributos_futuros(gdb, bbox)
    )
    tabla.to_parquet(config.PROCESSED_DIR / "agua_municipios.parquet", index=False)
    return ResumenAgua(
        municipios=len(tabla),
        imputados=int(tabla["estres_hidrico_imputado"].sum()),
        sin_dato=int(tabla["estres_hidrico_score"].isna().sum()),
        score_mediano=float(tabla["estres_hidrico_score"].median()),
        score_2050_mediano=float(tabla["estres_hidrico_2050"].median()),
    )
