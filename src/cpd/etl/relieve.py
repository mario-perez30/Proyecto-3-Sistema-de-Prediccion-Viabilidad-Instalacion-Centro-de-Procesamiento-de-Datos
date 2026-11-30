"""Relieve de cada municipio: pendiente media y porcentaje de terreno llano.

Un CPD necesita una parcela casi plana (menos movimiento de tierras, menos riesgo de
deslizamientos). La fuente es el **Copernicus DEM GLO-90** (modelo digital del terreno de 90 m,
AWS Open Data, sin registro), en teselas de 1° x 1°.

Flujo:

1. ``descargar``: baja a ``data/raw/mdt`` las teselas que cubren España (las que no existen en el
   bucket son mar y devuelven 404). Es reanudable: no repite lo que ya está descargado.
2. ``generar_pendientes``: cada tesela se remuestrea por bloques (media) a unos 180 m, se calcula
   la pendiente en % con el método de Horn y se guarda en la caché ``data/processed/pendiente``
   (una por tesela, no se versiona).
3. ``estadistica_zonal``: acumula, por municipio, las celdas, la suma de pendientes y las
   celdas llanas de cada tesela que toca. Los contornos son los de GISCO (:mod:`geometrias`).

Efecto borde: cada tesela se monta con un margen tomado de sus vecinas (si una vecina no existe es
mar y se rellena con 0 m, que es lo que usa el DEM sobre el agua), de modo que la pendiente en el
límite entre teselas no queda truncada.

Genera ``data/processed/relieve_municipios.parquet``.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import requests
import shapely
from rasterio import windows
from rasterio.errors import WindowError
from rasterio.features import rasterize
from rasterio.transform import Affine
from shapely.geometry.base import BaseGeometry
from shapely.strtree import STRtree

from cpd import config
from cpd.etl.descargas import descargar_fichero, guardar_meta
from cpd.etl.geometrias import leer_contornos_municipios

log = logging.getLogger(__name__)

# --- Fuente: Copernicus DEM GLO-90 en AWS Open Data --------------------------------------------
URL_BASE_DEM = "https://copernicus-dem-90m.s3.amazonaws.com"
LICENCIA_DEM = (
    "Copernicus DEM: uso libre con atribución. © DLR e.V. 2010-2014 y © Airbus Defence and "
    "Space GmbH 2014-2018, provisto bajo COPERNICUS por la UE y ESA"
)
PLANTILLA_CLAVE = "Copernicus_DSM_COG_30_{celda}_DEM"
PREFIJO_TESELA = "Copernicus_DSM_COG_30_"
SUFIJO_TESELA = "_DEM.tif"
NOMBRE_INDICE = "teselas.parquet"
CODIGO_NO_EXISTE = 404
PARALELISMO_DESCARGA = 4
# Esquina inferior-izquierda de cada tesela: latitud y longitud en [min, max).
LATITUD_MIN, LATITUD_MAX = 27, 44  # 27 N: sur de El Hierro; hasta 43-44 N: norte de Galicia
LONGITUD_MIN, LONGITUD_MAX = -19, 5  # 19 W: oeste de La Palma; hasta 4-5 E: Baleares

# --- Cálculo de la pendiente ---------------------------------------------------------------
FACTOR_REMUESTREO = 2  # GLO-90 (~90 m) -> bloques de 2x2 = ~180 m
TAM_TESELA_PX = 1200  # píxeles por lado de una tesela GLO-90 de 1 grado
MARGEN_PX = 1  # margen entre teselas, en píxeles remuestreados
METROS_POR_GRADO_LON = 111_320  # dx = res * este valor * cos(lat)
METROS_POR_GRADO_LAT = 110_540  # dy = res * este valor
UMBRAL_LLANO_PCT = 5.0  # una celda es llana si su pendiente es menor que este valor
VECINOS = (-1, 0, 1)
COLUMNAS_SALIDA = ["codigo_ine", "pendiente_media_pct", "pct_terreno_llano"]


@dataclass(frozen=True)
class Tesela:
    """Tesela de 1° x 1° identificada por su esquina inferior-izquierda (sur y oeste) en grados."""

    latitud_sur: int
    longitud_oeste: int

    @property
    def celda(self) -> str:
        """Código de la celda en el nombre del fichero, p. ej. ``N40_00_W004_00``."""
        ns = "N" if self.latitud_sur >= 0 else "S"
        eo = "E" if self.longitud_oeste >= 0 else "W"
        return f"{ns}{abs(self.latitud_sur):02d}_00_{eo}{abs(self.longitud_oeste):03d}_00"


def carpeta_dem() -> Path:
    """Carpeta de la zona bruta con las teselas del MDT."""
    return config.RAW_DIR / "mdt"


def carpeta_pendiente() -> Path:
    """Caché de pendientes por tesela (zona refinada, no se versiona)."""
    return config.PROCESSED_DIR / "pendiente"


def teselas_de_cobertura() -> list[Tesela]:
    """Teselas candidatas que cubren la península, Baleares, Canarias, Ceuta y Melilla."""
    return [
        Tesela(lat, lon)
        for lat in range(LATITUD_MIN, LATITUD_MAX)
        for lon in range(LONGITUD_MIN, LONGITUD_MAX)
    ]


def nombre_tesela(celda: str) -> str:
    """Nombre del GeoTIFF del DEM para una celda tipo ``N40_00_W004_00``."""
    return f"{PREFIJO_TESELA}{celda}{SUFIJO_TESELA}"


def url_tesela(celda: str) -> str:
    """URL del ``.tif`` de una tesela: ``<base>/<clave>/<clave>.tif``."""
    clave = PLANTILLA_CLAVE.format(celda=celda)
    return f"{URL_BASE_DEM}/{clave}/{clave}.tif"


# --- Descarga ------------------------------------------------------------------------------


def _descargar_una_tesela(tesela: Tesela, carpeta: Path) -> dict[str, object]:
    """Descarga una tesela; si el bucket responde 404 la marca como no disponible (mar)."""
    registro: dict[str, object] = {
        "celda": tesela.celda,
        "latitud_sur": tesela.latitud_sur,
        "longitud_oeste": tesela.longitud_oeste,
        "url": url_tesela(tesela.celda),
        "disponible": True,
    }
    try:
        descargar_fichero(str(registro["url"]), carpeta / nombre_tesela(tesela.celda))
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code != CODIGO_NO_EXISTE:
            raise
        log.debug("Tesela %s no existe en el bucket (mar)", tesela.celda)
        registro["disponible"] = False
    return registro


def descargar(carpeta: Path | None = None) -> pd.DataFrame:
    """Descarga las teselas del MDT a ``data/raw/mdt`` y devuelve el índice de teselas.

    Idempotente: si ``teselas.parquet`` ya existe no hace ninguna petición. El índice solo se
    escribe al terminar, así que una ejecución interrumpida se completa en la siguiente (las
    teselas ya bajadas no se piden de nuevo).
    """
    carpeta = carpeta or carpeta_dem()
    indice = carpeta / NOMBRE_INDICE
    if indice.exists():
        return pd.read_parquet(indice)
    carpeta.mkdir(parents=True, exist_ok=True)
    teselas = teselas_de_cobertura()
    with ThreadPoolExecutor(max_workers=PARALELISMO_DESCARGA) as grupo:
        registros = list(grupo.map(partial(_descargar_una_tesela, carpeta=carpeta), teselas))
    tabla = pd.DataFrame(registros)
    tabla.to_parquet(indice, index=False)
    disponibles = int(tabla["disponible"].sum())
    guardar_meta(
        carpeta,
        fuente="mdt",
        url=URL_BASE_DEM,
        licencia=LICENCIA_DEM,
        descripcion=(
            f"Copernicus DEM GLO-90 (teselas 1x1 grado): {disponibles} disponibles de "
            f"{len(teselas)} candidatas; el índice es {NOMBRE_INDICE}"
        ),
        filas=disponibles,
    )
    log.info("MDT: %d teselas disponibles de %d candidatas", disponibles, len(teselas))
    return tabla


# --- Pendiente por tesela ------------------------------------------------------------------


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
    metros_por_grado_lon: float = METROS_POR_GRADO_LON,
    metros_por_grado_lat: float = METROS_POR_GRADO_LAT,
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


def montar_con_margen(carpeta: Path, celda: str, tam: int, margen_px: int) -> np.ndarray:
    """Lee la tesela y el margen de sus 8 vecinas; lo que no existe queda a 0 (mar)."""
    n, m = tam, margen_px
    salida = np.zeros((n + 2 * m, n + 2 * m), dtype=np.float32)
    for d_lat in VECINOS:
        for d_lon in VECINOS:
            ruta = carpeta / nombre_tesela(celda_vecina(celda, d_lat, d_lon))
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
    carpeta: Path,
    celda: str,
    destino: Path,
    factor: int = FACTOR_REMUESTREO,
    tam: int = TAM_TESELA_PX,
    margen_px: int = MARGEN_PX,
) -> None:
    """Calcula y guarda la pendiente (%) de una tesela a ``factor`` x 90 m."""
    with rasterio.open(carpeta / nombre_tesela(celda)) as ds:
        origen_x, origen_y = ds.transform.c, ds.transform.f
        res = abs(ds.transform.a)
    elevacion = media_por_bloques(
        montar_con_margen(carpeta, celda, tam, margen_px * factor), factor
    )
    res_gruesa = res * factor
    filas = elevacion.shape[0]
    lat_filas = origen_y - (np.arange(filas) - margen_px + 0.5) * res_gruesa
    pendiente = pendiente_pct(elevacion, lat_filas, res_gruesa)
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
    ) as salida:
        salida.write(pendiente, 1)
    temporal.replace(destino)


def generar_pendientes(
    carpeta: Path,
    cache: Path,
    celdas: Sequence[str],
    factor: int = FACTOR_REMUESTREO,
    tam: int = TAM_TESELA_PX,
    margen_px: int = MARGEN_PX,
) -> list[str]:
    """Calcula la pendiente de cada celda que aún no esté en caché; devuelve las nuevas."""
    nuevas: list[str] = []
    for pos, celda in enumerate(celdas, start=1):
        destino = cache / f"{celda}.tif"
        if destino.is_file():
            continue
        calcular_pendiente_tesela(carpeta, celda, destino, factor, tam, margen_px)
        nuevas.append(celda)
        if pos % 25 == 0:
            log.info("Pendiente: %d/%d teselas revisadas", pos, len(celdas))
    return nuevas


# --- Estadística zonal ---------------------------------------------------------------------


def estadisticas_zonales_tesela(
    pendiente: np.ndarray,
    transform: Affine,
    geometrias: Sequence[BaseGeometry],
    umbral_llano_pct: float = UMBRAL_LLANO_PCT,
) -> np.ndarray:
    """Por geometría: ``[n_celdas, suma_pendiente, n_celdas_llanas]`` dentro de la tesela.

    Una celda cuenta en una geometría si su centro cae dentro (sin ``all_touched``), de modo
    que dos teselas contiguas nunca cuentan la misma celda dos veces.
    """
    alto, ancho = pendiente.shape
    completa = windows.Window(0, 0, ancho, alto)
    limites = windows.bounds(completa, transform)
    resultado = np.zeros((len(geometrias), 3), dtype=np.float64)
    for pos, geometria in enumerate(geometrias):
        recortada = shapely.clip_by_rect(geometria, *limites)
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


def pendiente_en_puntos(lon: np.ndarray, lat: np.ndarray, cache: Path) -> np.ndarray:
    """Pendiente (%) de la celda que contiene cada punto; NaN si ninguna tesela lo cubre."""
    salida = np.full(len(lon), np.nan, dtype=np.float64)
    for ruta in sorted(cache.glob("*.tif")):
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


def estadistica_zonal(
    contornos: gpd.GeoDataFrame, cache: Path, umbral_llano_pct: float = UMBRAL_LLANO_PCT
) -> pd.DataFrame:
    """``pendiente_media_pct`` y ``pct_terreno_llano`` (0-100) por ``codigo_ine`` (EPSG:4326).

    Acumula las celdas de todas las teselas de la caché que tocan cada municipio. Los
    municipios más pequeños que una celda (sin ninguna celda con el centro dentro) toman el
    valor de la celda que contiene su punto representativo (siempre dentro del polígono).
    """
    geoms = contornos.geometry.to_numpy()
    arbol = STRtree(geoms)
    acumulado = np.zeros((len(contornos), 3), dtype=np.float64)
    for ruta in sorted(cache.glob("*.tif")):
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
    n, suma, llanas = acumulado[:, 0], acumulado[:, 1].copy(), acumulado[:, 2].copy()
    sin_celdas = n == 0
    if sin_celdas.any():
        log.info(
            "Municipios sin celda con el centro dentro (se usa su punto): %d", sin_celdas.sum()
        )
        puntos = contornos.geometry[sin_celdas].representative_point()
        valores = pendiente_en_puntos(puntos.x.to_numpy(), puntos.y.to_numpy(), cache)
        n[sin_celdas] = np.where(np.isnan(valores), 0, 1)
        suma[sin_celdas] = np.nan_to_num(valores)
        llanas[sin_celdas] = (valores < umbral_llano_pct).astype(float)
    con_datos = n > 0
    resultado = pd.DataFrame({"codigo_ine": contornos["codigo_ine"].to_numpy()})
    resultado["pendiente_media_pct"] = np.where(con_datos, suma / np.where(con_datos, n, 1), np.nan)
    resultado["pct_terreno_llano"] = np.where(
        con_datos, 100.0 * llanas / np.where(con_datos, n, 1), np.nan
    )
    return resultado[COLUMNAS_SALIDA]


@dataclass
class ResumenRelieve:
    """Cifras del relieve para imprimir en la CLI."""

    municipios: int
    teselas_nuevas: int
    teselas_en_cache: int
    sin_dato: int
    pendiente_mediana_pct: float
    pct_llano_mediano: float

    @property
    def correcto(self) -> bool:
        """Todos los municipios tienen pendiente."""
        return self.sin_dato == 0


def ejecutar() -> ResumenRelieve:
    """Descarga el MDT (si falta), calcula la caché de pendientes y escribe el parquet.

    Escribe ``data/processed/relieve_municipios.parquet`` con una fila por municipio de
    ``municipios.parquet`` (``codigo_ine, pendiente_media_pct, pct_terreno_llano``).
    """
    config.asegurar_directorios()
    teselas = descargar()
    celdas = teselas.loc[teselas["disponible"], "celda"].tolist()
    nuevas = generar_pendientes(carpeta_dem(), carpeta_pendiente(), celdas)
    log.info("Pendiente: %d teselas nuevas, %d en caché", len(nuevas), len(celdas) - len(nuevas))
    base = pd.read_parquet(config.PROCESSED_DIR / "municipios.parquet", columns=["codigo_ine"])
    zonal = estadistica_zonal(leer_contornos_municipios(), carpeta_pendiente())
    tabla = base.merge(zonal, on="codigo_ine", how="left", validate="one_to_one")
    tabla.to_parquet(config.PROCESSED_DIR / "relieve_municipios.parquet", index=False)
    return ResumenRelieve(
        municipios=len(tabla),
        teselas_nuevas=len(nuevas),
        teselas_en_cache=len(celdas) - len(nuevas),
        sin_dato=int(tabla["pendiente_media_pct"].isna().sum()),
        pendiente_mediana_pct=float(tabla["pendiente_media_pct"].median()),
        pct_llano_mediano=float(tabla["pct_terreno_llano"].median()),
    )
