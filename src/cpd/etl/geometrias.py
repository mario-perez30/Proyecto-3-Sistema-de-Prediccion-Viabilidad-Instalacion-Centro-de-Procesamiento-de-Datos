"""Contornos municipales y GeoJSON simplificado para el mapa clicable del dashboard.

La fuente es la misma que usa :mod:`cpd.etl.municipios`: las unidades administrativas locales
(LAU 2024) de Eurostat GISCO, ya descargadas en ``data/raw/gisco``. Así los contornos salen con
los mismos códigos INE que ``data/processed/municipios.parquet`` (8.132 municipios).

Este módulo hace dos cosas:

* :func:`leer_contornos`: GeoDataFrame ``codigo_ine | geometry`` (EPSG:4326, geometrías válidas)
  que reutilizan el relieve y el resto de módulos que necesitan el polígono del municipio.
* :func:`ejecutar`: simplifica los contornos y escribe ``data/processed/mapa_municipios.geojson``
  con las propiedades ``codigo_ine`` y ``nombre``.

La simplificación es topológica (``coverage_simplify``): las fronteras compartidas entre dos
municipios se simplifican igual y no aparecen huecos ni solapes entre vecinos. Se hace en un CRS
métrico (EPSG:3035) para que la tolerancia sea en metros.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
from shapely.validation import make_valid

from cpd import config

log = logging.getLogger(__name__)

NOMBRE_LAU = "LAU_RG_01M_2024_4326.geojson"
NOMBRE_MAPA = "mapa_municipios.geojson"
PAIS_LAU = "ES"
CRS_GEOGRAFICO = "EPSG:4326"
#: LAEA Europa: proyección de área igual en metros; vale también para Canarias.
CRS_METRICO = "EPSG:3035"
LONGITUD_CODIGO_INE = 5
#: Tolerancia de simplificación del mapa, en metros (compromiso entre detalle y peso).
TOLERANCIA_MAPA_M = 300
#: Decimales de las coordenadas del GeoJSON (5 decimales ≈ 1 m).
DECIMALES_MAPA = 5
#: Tamaño máximo del GeoJSON del mapa: se sirve entero al navegador.
TAMANO_MAX_MAPA_MB = 15
BYTES_POR_MB = 1_000_000


def ruta_lau() -> Path:
    """GeoJSON de GISCO que descarga :mod:`cpd.etl.municipios`."""
    return config.RAW_DIR / "gisco" / NOMBRE_LAU


def ruta_mapa() -> Path:
    """Destino del GeoJSON del mapa."""
    return config.PROCESSED_DIR / NOMBRE_MAPA


def _codigo_ine(gisco_id: pd.Series) -> pd.Series:
    """Código INE de 5 cifras: el final de ``GISCO_ID`` (``ES_28079`` -> ``28079``)."""
    return gisco_id.astype(str).str.split("_").str[-1].str.strip().str.zfill(LONGITUD_CODIGO_INE)


def reparar_geometrias(contornos: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Devuelve una copia con ``make_valid`` aplicado a las geometrías inválidas."""
    salida = contornos.copy()
    invalidas = ~salida.geometry.is_valid
    if invalidas.any():
        log.info("Reparando %d geometrías inválidas", int(invalidas.sum()))
        salida.loc[invalidas, salida.geometry.name] = salida.geometry[invalidas].apply(make_valid)
    return salida


def leer_contornos(ruta: Path | None = None, codigos: pd.Series | None = None) -> gpd.GeoDataFrame:
    """Contornos municipales de GISCO: ``codigo_ine | geometry`` en EPSG:4326, geometrías válidas.

    Solo se leen las entidades de España y se descartan las que no tienen geometría. Si el
    mismo código aparece dos veces se conserva la primera, igual que hace
    :func:`cpd.etl.municipios.leer_lau` (así superficie, centroide y contorno coinciden).
    ``codigos`` (opcional) limita el resultado a esos códigos INE, p. ej. los de
    ``municipios.parquet``; los que falten en GISCO se avisan en el log.
    """
    ruta = ruta or ruta_lau()
    bruto = gpd.read_file(
        ruta,
        engine="pyogrio",
        where=f"CNTR_CODE = '{PAIS_LAU}'",
        columns=["CNTR_CODE", "GISCO_ID"],
    )
    bruto = bruto[bruto.geometry.notna() & ~bruto.geometry.is_empty]
    contornos = gpd.GeoDataFrame(
        {"codigo_ine": _codigo_ine(bruto["GISCO_ID"]).to_numpy()},
        geometry=bruto.geometry.to_numpy(),
        crs=bruto.crs or CRS_GEOGRAFICO,
    ).drop_duplicates("codigo_ine")
    if codigos is not None:
        contornos = contornos[contornos["codigo_ine"].isin(codigos)]
        faltan = sorted(set(codigos) - set(contornos["codigo_ine"]))
        if faltan:
            log.warning("%d municipios sin contorno en GISCO: %s", len(faltan), faltan[:10])
    contornos = reparar_geometrias(contornos).to_crs(CRS_GEOGRAFICO)
    return contornos.sort_values("codigo_ine").reset_index(drop=True)


def leer_contornos_municipios(ruta: Path | None = None) -> gpd.GeoDataFrame:
    """Contornos de los municipios de ``data/processed/municipios.parquet`` (8.132).

    Es el punto de entrada para relieve, agua u otros módulos que necesitan el polígono: el
    resultado tiene exactamente los municipios de la tabla base de Mario.
    """
    municipios = pd.read_parquet(
        config.PROCESSED_DIR / "municipios.parquet", columns=["codigo_ine"]
    )
    return leer_contornos(ruta, municipios["codigo_ine"])


def simplificar(
    contornos: gpd.GeoDataFrame, tolerancia_m: float = TOLERANCIA_MAPA_M
) -> gpd.GeoDataFrame:
    """Simplificación topológica (cobertura) con tolerancia en metros; devuelve EPSG:4326.

    Si algún polígono queda vacío por la simplificación se conserva el original.
    """
    metrico = contornos.to_crs(CRS_METRICO)
    simples = shapely.coverage_simplify(metrico.geometry.to_numpy(), tolerancia_m)
    vacias = shapely.is_empty(simples) | shapely.is_missing(simples)
    simples[vacias] = metrico.geometry.to_numpy()[vacias]
    simplificados = metrico.set_geometry(
        gpd.GeoSeries(simples, index=metrico.index, crs=CRS_METRICO)
    )
    return simplificados.to_crs(contornos.crs)


def escribir_geojson(
    mapa: gpd.GeoDataFrame, destino: Path, decimales: int = DECIMALES_MAPA
) -> Path:
    """Escribe el GeoJSON (RFC 7946) con las coordenadas redondeadas a ``decimales``."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".part")
    mapa.to_file(
        temporal, driver="GeoJSON", engine="pyogrio", COORDINATE_PRECISION=decimales, RFC7946="YES"
    )
    temporal.replace(destino)
    return destino


def construir_mapa(
    contornos: gpd.GeoDataFrame, nombres: pd.DataFrame, tolerancia_m: float = TOLERANCIA_MAPA_M
) -> gpd.GeoDataFrame:
    """Contornos simplificados con las propiedades ``codigo_ine`` y ``nombre``.

    ``nombres`` trae ``codigo_ine`` y ``nombre`` (los de ``municipios.parquet``). Los
    municipios sin nombre en la tabla quedan con el código como nombre.
    """
    mapa = simplificar(contornos, tolerancia_m)
    unido = mapa.merge(
        nombres[["codigo_ine", "nombre"]].drop_duplicates("codigo_ine"),
        on="codigo_ine",
        how="left",
        validate="one_to_one",
    )
    unido["nombre"] = unido["nombre"].fillna(unido["codigo_ine"])
    return unido[["codigo_ine", "nombre", "geometry"]]


@dataclass
class ResumenGeometrias:
    """Cifras del GeoJSON del mapa para imprimir en la CLI."""

    municipios: int
    tamano_mb: float
    geometrias_invalidas: int
    ruta: Path

    @property
    def correcto(self) -> bool:
        """Todas las geometrías son válidas y el fichero cabe en el límite de tamaño."""
        return self.geometrias_invalidas == 0 and self.tamano_mb <= TAMANO_MAX_MAPA_MB


def ejecutar() -> ResumenGeometrias:
    """Genera ``data/processed/mapa_municipios.geojson`` a partir de GISCO y ``municipios.parquet``.

    Lanza ``ValueError`` si falta algún municipio de la tabla base o si el fichero supera
    ``TAMANO_MAX_MAPA_MB``.
    """
    config.asegurar_directorios()
    municipios = pd.read_parquet(config.PROCESSED_DIR / "municipios.parquet")
    contornos = leer_contornos(codigos=municipios["codigo_ine"])
    if len(contornos) != len(municipios):
        raise ValueError(
            f"Faltan contornos: {len(contornos)} de {len(municipios)} municipios en GISCO"
        )
    mapa = construir_mapa(contornos, municipios)
    destino = escribir_geojson(mapa, ruta_mapa())
    tamano_mb = destino.stat().st_size / BYTES_POR_MB
    resumen = ResumenGeometrias(
        municipios=len(mapa),
        tamano_mb=round(tamano_mb, 2),
        geometrias_invalidas=int((~mapa.geometry.is_valid).sum()),
        ruta=destino,
    )
    if tamano_mb > TAMANO_MAX_MAPA_MB:
        raise ValueError(
            f"El GeoJSON del mapa pesa {tamano_mb:.1f} MB (máximo {TAMANO_MAX_MAPA_MB})"
        )
    log.info("Mapa: %d municipios, %.1f MB", resumen.municipios, resumen.tamano_mb)
    return resumen
