"""Municipios de España: descarga, normalización (silver) y GeoJSON simplificado (gold).

Punto de entrada: ``uv run python -m p3_planificacion_cpd.geo.municipios``.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
import shapely
import yaml
from shapely.validation import make_valid

from p3_planificacion_cpd import rutas

LOG = logging.getLogger(__name__)

NOMBRE_BRUTO = "municipios.geojson"
NOMBRE_META = "_meta.json"
COLUMNAS_SILVER = [
    "cod_ine",
    "nombre",
    "cod_provincia",
    "provincia",
    "cod_ccaa",
    "ccaa",
    "superficie_km2",
    "lon",
    "lat",
    "geometry",
]
COLUMNAS_MAPA = ["cod_ine", "nombre", "provincia", "geometry"]
M2_POR_KM2 = 1_000_000
LONGITUD_COD_INE = 5
LONGITUD_COD_PROVINCIA = 2


def cargar_config() -> dict[str, Any]:
    """Lee la sección ``municipios`` de ``config/geo.yaml``."""
    with (rutas.CONFIG / "geo.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)["municipios"]


def ruta_bronze() -> Path:
    """Carpeta bronze de los límites municipales."""
    return rutas.BRONZE / "municipios"


def ruta_silver() -> Path:
    """GeoParquet con los municipios normalizados."""
    return rutas.SILVER / "geo" / "municipios.parquet"


def ruta_gold() -> Path:
    """GeoJSON simplificado para el mapa del dashboard."""
    return rutas.GOLD / "mapa_municipios.geojson"


def _descargar_fichero(url: str, destino: Path, cfg: dict[str, Any]) -> None:
    """Descarga en streaming con reintentos sencillos; escribe a un temporal y renombra."""
    temporal = destino.with_suffix(destino.suffix + ".part")
    ultimo_error: Exception | None = None
    for intento in range(1, cfg["reintentos"] + 1):
        try:
            with requests.get(url, stream=True, timeout=cfg["timeout_s"]) as resp:
                resp.raise_for_status()
                with temporal.open("wb") as f:
                    for bloque in resp.iter_content(cfg["tam_bloque_bytes"]):
                        f.write(bloque)
            temporal.replace(destino)
            return
        except requests.RequestException as exc:
            ultimo_error = exc
            LOG.warning("Descarga fallida (intento %d/%d): %s", intento, cfg["reintentos"], exc)
            time.sleep(cfg["pausa_reintento_s"])
    raise RuntimeError(f"No se pudo descargar {url}") from ultimo_error


def descargar_municipios(carpeta: Path | None = None, forzar: bool = False) -> Path:
    """Descarga los polígonos municipales a bronze y escribe ``_meta.json``.

    Idempotente: si el GeoJSON ya existe no vuelve a descargar (salvo ``forzar``).
    Devuelve la ruta del GeoJSON bruto.
    """
    cfg = cargar_config()
    carpeta = carpeta or ruta_bronze()
    carpeta.mkdir(parents=True, exist_ok=True)
    bruto = carpeta / NOMBRE_BRUTO
    if bruto.exists() and not forzar:
        LOG.info("Ya existe %s; no se descarga de nuevo", bruto)
        return bruto
    _descargar_fichero(cfg["url"], bruto, cfg["descarga"])
    meta = {
        "fuente": cfg["fuente"],
        "url": cfg["url"],
        "licencia": cfg["licencia"],
        "fecha_descarga": datetime.now(UTC).isoformat(timespec="seconds"),
        "filas": len(gpd.read_file(bruto)),
        "tam_bytes": bruto.stat().st_size,
    }
    (carpeta / NOMBRE_META).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return bruto


def normalizar_cod_ine(serie: pd.Series, longitud: int = LONGITUD_COD_INE) -> pd.Series:
    """Devuelve el código como texto de ``longitud`` dígitos con ceros a la izquierda.

    Acepta enteros, flotantes (``1001.0``) o texto. Lanza ``ValueError`` si algún valor
    no queda como cadena de dígitos de esa longitud.
    """
    texto = serie.astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
    resultado = texto.str.zfill(longitud)
    valido = resultado.str.fullmatch(rf"\d{{{longitud}}}").fillna(False).astype(bool)
    if not valido.all():
        raise ValueError(f"Códigos no válidos: {resultado[~valido].head().tolist()}")
    return resultado.astype(object)


def reparar_geometrias(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Aplica ``make_valid`` a las geometrías inválidas y devuelve una copia."""
    salida = gdf.copy()
    invalidas = ~salida.geometry.is_valid
    if invalidas.any():
        salida.loc[invalidas, salida.geometry.name] = salida.geometry[invalidas].apply(make_valid)
    return salida


def calcular_superficie_km2(gdf: gpd.GeoDataFrame, crs_area: str) -> pd.Series:
    """Superficie en km² calculada tras proyectar a un CRS de área igual."""
    return gdf.geometry.to_crs(crs_area).area / M2_POR_KM2


def filtrar_municipios_reales(
    gdf: gpd.GeoDataFrame, prov_min: int, prov_max: int
) -> gpd.GeoDataFrame:
    """Descarta entidades sin municipio INE (comunidades 53xxx, peñones e islas 54xxx).

    Se queda con los códigos cuyo prefijo de provincia está en ``[prov_min, prov_max]``.
    """
    prefijo = gdf["cod_ine"].str[:LONGITUD_COD_PROVINCIA].astype(int)
    return gdf[prefijo.between(prov_min, prov_max)].copy()


def eliminar_duplicados_por_codigo(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Un solo registro por ``cod_ine``: la fuente repite algunos con nombre alternativo.

    Conserva el nombre más largo (suele ser el oficial bilingüe) y, a igualdad, el primero
    por orden alfabético, de forma determinista. La geometría de los duplicados es idéntica.
    """
    orden = gdf.assign(_largo=gdf["nombre"].str.len()).sort_values(
        ["cod_ine", "_largo", "nombre"], ascending=[True, False, True]
    )
    return orden.drop_duplicates("cod_ine").drop(columns="_largo")


def normalizar_municipios(
    bruto: gpd.GeoDataFrame, cfg: dict[str, Any] | None = None
) -> gpd.GeoDataFrame:
    """Convierte el GeoJSON bruto a la tabla silver de municipios.

    Columnas: ``COLUMNAS_SILVER``; geometría válida en el CRS de salida. Lanza
    ``ValueError`` si faltan campos o hay códigos INE inválidos.
    """
    cfg = cfg or cargar_config()
    faltan = set(cfg["campos"]) - set(bruto.columns)
    if faltan:
        raise ValueError(f"Faltan campos en la fuente: {sorted(faltan)}")
    if bruto.crs is None:
        bruto = bruto.set_crs(cfg["crs_origen"])
    gdf = bruto.rename(columns=cfg["campos"])[[*cfg["campos"].values(), "geometry"]]
    gdf = gdf.to_crs(cfg["crs_salida"])
    gdf["cod_ine"] = normalizar_cod_ine(gdf["cod_ine"])
    gdf["cod_provincia"] = normalizar_cod_ine(gdf["cod_provincia"], LONGITUD_COD_PROVINCIA)
    gdf["cod_ccaa"] = normalizar_cod_ine(gdf["cod_ccaa"], LONGITUD_COD_PROVINCIA)
    gdf = filtrar_municipios_reales(gdf, cfg["prov_ine_min"], cfg["prov_ine_max"])
    gdf = eliminar_duplicados_por_codigo(gdf)
    desajuste = gdf["cod_ine"].str[:LONGITUD_COD_PROVINCIA] != gdf["cod_provincia"]
    if desajuste.any():
        raise ValueError(f"cod_ine y cod_provincia no coinciden en {int(desajuste.sum())} filas")
    gdf = reparar_geometrias(gdf)
    gdf["superficie_km2"] = calcular_superficie_km2(gdf, cfg["crs_area"])
    puntos = gdf.geometry.representative_point()
    gdf["lon"] = puntos.x
    gdf["lat"] = puntos.y
    return gdf[COLUMNAS_SILVER].sort_values("cod_ine").reset_index(drop=True)


def simplificar_para_mapa(
    gdf: gpd.GeoDataFrame, tolerancia_m: float, crs_area: str
) -> gpd.GeoDataFrame:
    """Simplificación topológica (cobertura): las fronteras compartidas se simplifican igual.

    Se trabaja en el CRS métrico ``crs_area`` para que la tolerancia sea en metros y se
    devuelve en el CRS original.
    """
    proyectado = gdf.to_crs(crs_area)
    simples = shapely.coverage_simplify(proyectado.geometry.to_numpy(), tolerancia_m)
    proyectado = proyectado.set_geometry(gpd.GeoSeries(simples, index=gdf.index, crs=crs_area))
    return proyectado.to_crs(gdf.crs)


def escribir_geojson_mapa(gdf: gpd.GeoDataFrame, destino: Path, decimales: int) -> None:
    """Escribe el GeoJSON del mapa (solo ``COLUMNAS_MAPA``) con coordenadas redondeadas."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    gdf[COLUMNAS_MAPA].to_file(
        destino,
        driver="GeoJSON",
        engine="pyogrio",
        COORDINATE_PRECISION=decimales,
        RFC7946="YES",
    )


def construir_capa_municipios(forzar: bool = False) -> gpd.GeoDataFrame:
    """Pipeline completo: bronze -> silver (GeoParquet) -> gold (GeoJSON simplificado)."""
    cfg = cargar_config()
    bruto = gpd.read_file(descargar_municipios(forzar=forzar))
    silver = normalizar_municipios(bruto, cfg)
    ruta_silver().parent.mkdir(parents=True, exist_ok=True)
    silver.to_parquet(ruta_silver(), index=False)
    mapa = simplificar_para_mapa(silver, cfg["mapa"]["tolerancia_m"], cfg["crs_area"])
    escribir_geojson_mapa(mapa, ruta_gold(), cfg["mapa"]["decimales"])
    return silver


def main() -> None:
    """Ejecuta el pipeline de municipios y muestra un resumen."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    silver = construir_capa_municipios()
    mb = ruta_gold().stat().st_size / 1e6
    LOG.info("Municipios: %d; GeoJSON del mapa: %.1f MB", len(silver), mb)


if __name__ == "__main__":
    main()
