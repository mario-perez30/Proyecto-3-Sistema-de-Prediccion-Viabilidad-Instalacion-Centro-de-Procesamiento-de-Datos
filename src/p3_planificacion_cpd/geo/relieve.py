"""Pendiente del terreno por municipio a partir del Copernicus DEM GLO-90.

Flujo: (1) cada tesela de 1° x 1° se remuestrea por bloques (media) a ~180 m, se calcula la
pendiente en % con el método de Horn y se guarda en una caché por tesela; (2) la
estadística zonal acumula, por municipio, el número de celdas, la suma de pendientes y las
celdas llanas de cada tesela que toca.

Efecto borde: cada tesela se monta con un margen de ``margen_px`` píxeles tomados de sus
vecinas (si una vecina no existe es mar y se rellena con 0 m, que es lo que usa el DEM sobre
el agua), de modo que la pendiente en el límite entre teselas no queda truncada.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio import windows
from rasterio.errors import WindowError
from rasterio.features import rasterize
from rasterio.transform import Affine
from shapely.geometry.base import BaseGeometry
from shapely.strtree import STRtree

LOG = logging.getLogger(__name__)

PREFIJO_TESELA = "Copernicus_DSM_COG_30_"
SUFIJO_TESELA = "_DEM.tif"
VECINOS = (-1, 0, 1)


def nombre_tesela(celda: str) -> str:
    """Nombre del GeoTIFF del DEM para una celda tipo ``N40_00_W004_00``."""
    return f"{PREFIJO_TESELA}{celda}{SUFIJO_TESELA}"


def celda_vecina(celda: str, d_lat: int, d_lon: int) -> str:
    """Celda desplazada ``d_lat`` grados al norte y ``d_lon`` al este de ``celda``."""
    lat = int(celda[1:3]) * (1 if celda[0] == "N" else -1) + d_lat
    lon = int(celda[8:11]) * (1 if celda[7] == "E" else -1) + d_lon
    return (
        f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00"
    )


def media_por_bloques(matriz: np.ndarray, factor: int) -> np.ndarray:
    """Remuestrea por la media de bloques ``factor`` x ``factor`` (lados múltiplos de factor)."""
    filas, columnas = matriz.shape
    if filas % factor or columnas % factor:
        raise ValueError(f"Forma {matriz.shape} no divisible por el factor {factor}")
    bloques = matriz.reshape(filas // factor, factor, columnas // factor, factor)
    return bloques.mean(axis=(1, 3), dtype=np.float64).astype(np.float32)


def pendiente_pct(
    elevacion: np.ndarray,
    lat_filas: np.ndarray,
    resolucion_grados: float,
    metros_por_grado_lon: float,
    metros_por_grado_lat: float,
) -> np.ndarray:
    """Pendiente en % (método de Horn) de una rejilla en grados con celda corregida por latitud.

    ``lat_filas`` es la latitud (grados) de cada fila de ``elevacion``. El tamaño de celda en
    metros es ``dx = res * metros_por_grado_lon * cos(lat)`` y ``dy = res * metros_por_grado_lat``.
    Devuelve una matriz con un píxel menos por cada lado (el borde no tiene vecinos).
    """
    z = elevacion.astype(np.float64)
    dx = (resolucion_grados * metros_por_grado_lon * np.cos(np.radians(lat_filas)))[1:-1, None]
    dy = resolucion_grados * metros_por_grado_lat
    a, b, c = z[:-2, :-2], z[:-2, 1:-1], z[:-2, 2:]
    d, f = z[1:-1, :-2], z[1:-1, 2:]
    g, h, i = z[2:, :-2], z[2:, 1:-1], z[2:, 2:]
    dz_dx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * dx)
    dz_dy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * dy)
    return (100.0 * np.hypot(dz_dx, dz_dy)).astype(np.float32)


def _rangos_vecino(delta: int, n: int, m: int) -> tuple[slice, slice]:
    """Trozo de la vecina (``src``) y destino en la matriz con margen (``dst``) en un eje.

    ``delta`` es -1 (vecina del lado de índices bajos), 0 (la propia) o 1 (índices altos).
    """
    if delta == 0:
        return slice(0, n), slice(m, m + n)
    if delta < 0:
        return slice(n - m, n), slice(0, m)
    return slice(0, m), slice(m + n, 2 * m + n)


def montar_con_margen(carpeta_dem: Path, celda: str, tam: int, margen_px: int) -> np.ndarray:
    """Lee la tesela y el margen de sus 8 vecinas; lo que no existe queda a 0 (mar)."""
    n, m = tam, margen_px
    salida = np.zeros((n + 2 * m, n + 2 * m), dtype=np.float32)
    for d_lat in VECINOS:
        for d_lon in VECINOS:
            ruta = carpeta_dem / nombre_tesela(celda_vecina(celda, d_lat, d_lon))
            if not ruta.is_file():
                continue
            # Norte = filas bajas de la matriz: la vecina al norte aporta sus últimas filas.
            src_f, dst_f = _rangos_vecino(-d_lat, n, m)
            src_c, dst_c = _rangos_vecino(d_lon, n, m)
            ventana = windows.Window(
                src_c.start, src_f.start, src_c.stop - src_c.start, src_f.stop - src_f.start
            )
            with rasterio.open(ruta) as ds:
                if ds.width != n or ds.height != n:
                    raise ValueError(
                        f"{ruta.name}: se esperaba {n}x{n}, hay {ds.width}x{ds.height}"
                    )
                salida[dst_f, dst_c] = np.nan_to_num(ds.read(1, window=ventana), nan=0.0)
    return salida


def calcular_pendiente_tesela(
    carpeta_dem: Path, celda: str, destino: Path, cfg: dict[str, Any]
) -> None:
    """Calcula y guarda la pendiente (%) de una tesela a ``cfg['factor_remuestreo']`` x 90 m."""
    factor = cfg["factor_remuestreo"]
    tam = cfg["tam_tesela_px"]
    margen = cfg["margen_px"] * factor
    with rasterio.open(carpeta_dem / nombre_tesela(celda)) as ds:
        origen_x, origen_y = ds.transform.c, ds.transform.f
        res = abs(ds.transform.a)
    elevacion = media_por_bloques(montar_con_margen(carpeta_dem, celda, tam, margen), factor)
    res_gruesa = res * factor
    margen_grueso = cfg["margen_px"]
    filas = elevacion.shape[0]
    lat_filas = origen_y - (np.arange(filas) - margen_grueso + 0.5) * res_gruesa
    pendiente = pendiente_pct(
        elevacion, lat_filas, res_gruesa, cfg["metros_por_grado_lon"], cfg["metros_por_grado_lat"]
    )
    # El margen de 1 píxel grueso se consumió en el borde de la derivada: queda tam/factor.
    transform = Affine(res_gruesa, 0, origen_x, 0, -res_gruesa, origen_y)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".tmp")
    with rasterio.open(
        temporal,
        "w",
        driver="GTiff",
        width=pendiente.shape[1],
        height=pendiente.shape[0],
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
        compress="deflate",
        predictor=3,
    ) as out:
        out.write(pendiente, 1)
    temporal.replace(destino)


def generar_pendientes(
    carpeta_dem: Path, carpeta_pendiente: Path, celdas: Sequence[str], cfg: dict[str, Any]
) -> list[str]:
    """Calcula la pendiente de cada celda que aún no esté en caché; devuelve las nuevas."""
    nuevas: list[str] = []
    for pos, celda in enumerate(celdas, start=1):
        destino = carpeta_pendiente / f"{celda}.tif"
        if destino.is_file():
            continue
        calcular_pendiente_tesela(carpeta_dem, celda, destino, cfg)
        nuevas.append(celda)
        if pos % 25 == 0:
            LOG.info("Pendiente: %d/%d teselas revisadas", pos, len(celdas))
    return nuevas


def estadisticas_zonales_tesela(
    pendiente: np.ndarray,
    transform: Affine,
    geometrias: Sequence[BaseGeometry],
    umbral_llano_pct: float,
) -> np.ndarray:
    """Por geometría: ``[n_celdas, suma_pendiente, n_celdas_llanas]`` dentro de la tesela.

    Una celda cuenta en una geometría si su centro cae dentro (sin ``all_touched``), de modo
    que dos teselas contiguas nunca cuentan la misma celda dos veces.
    """
    alto, ancho = pendiente.shape
    completa = windows.Window(0, 0, ancho, alto)
    limites = windows.bounds(completa, transform)
    caja = shapely.box(limites[0], limites[1], limites[2], limites[3])
    resultado = np.zeros((len(geometrias), 3), dtype=np.float64)
    for pos, geometria in enumerate(geometrias):
        recortada = shapely.clip_by_rect(geometria, *caja.bounds)
        if recortada.is_empty:
            continue
        try:
            ventana = (
                windows.from_bounds(*recortada.bounds, transform=transform)
                .round_offsets(op="floor")
                .round_lengths(op="ceil")
                .intersection(completa)
            )
        except WindowError:
            continue
        if ventana.width < 1 or ventana.height < 1:
            continue
        mascara = rasterize(
            [(recortada, 1)],
            out_shape=(int(ventana.height), int(ventana.width)),
            transform=windows.transform(ventana, transform),
            fill=0,
            dtype="uint8",
        ).astype(bool)
        valores = pendiente[ventana.toslices()][mascara]
        resultado[pos] = (
            valores.size,
            float(valores.sum()),
            int((valores < umbral_llano_pct).sum()),
        )
    return resultado


def estadistica_zonal(
    municipios: gpd.GeoDataFrame, carpeta_pendiente: Path, umbral_llano_pct: float
) -> pd.DataFrame:
    """``pct_terreno_llano`` y ``pendiente_media_pct`` por ``cod_ine`` (EPSG:4326).

    Acumula las celdas de todas las teselas de la caché que tocan cada municipio. Los
    municipios más pequeños que una celda (sin ninguna celda con el centro dentro) toman el
    valor de la celda que contiene su punto representativo.
    """
    geoms = municipios.geometry.to_numpy()
    arbol = STRtree(geoms)
    acumulado = np.zeros((len(municipios), 3), dtype=np.float64)
    for ruta in sorted(carpeta_pendiente.glob("*.tif")):
        with rasterio.open(ruta) as ds:
            pendiente = ds.read(1)
            transform = ds.transform
            caja = shapely.box(*ds.bounds)
        candidatos = arbol.query(caja, predicate="intersects")
        if len(candidatos) == 0:
            continue
        acumulado[candidatos] += estadisticas_zonales_tesela(
            pendiente, transform, geoms[candidatos], umbral_llano_pct
        )
    resultado = pd.DataFrame(
        {"cod_ine": municipios["cod_ine"].to_numpy(), "n": acumulado[:, 0], "suma": acumulado[:, 1]}
    )
    resultado["llanas"] = acumulado[:, 2]
    sin_celdas = resultado["n"] == 0
    if sin_celdas.any():
        LOG.info(
            "Municipios sin celda con el centro dentro (se usa su punto): %d", sin_celdas.sum()
        )
        valores = pendiente_en_puntos(
            municipios.loc[sin_celdas.to_numpy(), "lon"].to_numpy(),
            municipios.loc[sin_celdas.to_numpy(), "lat"].to_numpy(),
            carpeta_pendiente,
        )
        resultado.loc[sin_celdas, "n"] = np.where(np.isnan(valores), 0, 1)
        resultado.loc[sin_celdas, "suma"] = np.nan_to_num(valores)
        resultado.loc[sin_celdas, "llanas"] = (valores < umbral_llano_pct).astype(float)
    con_datos = resultado["n"] > 0
    resultado["pendiente_media_pct"] = np.where(
        con_datos, resultado["suma"] / resultado["n"], np.nan
    )
    resultado["pct_terreno_llano"] = np.where(
        con_datos, 100.0 * resultado["llanas"] / resultado["n"], np.nan
    )
    return resultado[["cod_ine", "pct_terreno_llano", "pendiente_media_pct"]]


def pendiente_en_puntos(lon: np.ndarray, lat: np.ndarray, carpeta_pendiente: Path) -> np.ndarray:
    """Pendiente (%) de la celda que contiene cada punto; NaN si ninguna tesela lo cubre."""
    salida = np.full(len(lon), np.nan, dtype=np.float64)
    for ruta in sorted(carpeta_pendiente.glob("*.tif")):
        with rasterio.open(ruta) as ds:
            izq, abajo, der, arriba = ds.bounds
            dentro = np.flatnonzero(
                (lon >= izq) & (lon < der) & (lat > abajo) & (lat <= arriba) & np.isnan(salida)
            )
            if dentro.size == 0:
                continue
            muestras = list(ds.sample(zip(lon[dentro], lat[dentro], strict=True)))
            salida[dentro] = np.array(muestras, dtype=np.float64)[:, 0]
    return salida
