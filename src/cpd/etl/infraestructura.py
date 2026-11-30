"""Infraestructura de apoyo de cada municipio: red eléctrica de alta tensión, puertos y suelo industrial.

Un CPD necesita una subestación de alta tensión cerca (la conexión de decenas de MW solo es viable
a 220 o 400 kV), un puerto cerca si depende de cables submarinos o logística marítima y, para
construir, suelo clasificado como industrial. Todo sale de **OpenStreetMap** (API Overpass, ODbL):

* **Subestaciones** (``power=substation``): se toma el voltaje máximo de la etiqueta ``voltage`` y
  se mide la distancia a la más cercana de al menos 220 kV y de al menos 400 kV.
* **Puertos** (``landuse=port`` y ``harbour=yes``): se excluyen por nombre los puertos deportivos,
  clubes náuticos y marinas, que no mueven carga ni alojan cables.
* **Suelo industrial** (``landuse=industrial``): polígonos; el porcentaje es la parte del término
  municipal que ocupan, con los solapes unidos para no contar dos veces el mismo suelo. Los
  contornos municipales son los de Eurostat GISCO (``data/raw/gisco``, los de ``municipios``).

Las distancias son en línea recta (gran círculo) desde el centroide del municipio. Las respuestas de
Overpass se guardan tal cual en ``data/raw/osm`` y no se vuelven a pedir. Las salidas de autovía y
los aeropuertos son de ``transporte``. Genera ``data/processed/infraestructura_municipios.parquet``.
"""

from __future__ import annotations

import json
import logging
import re
import time
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import shapely
from requests.adapters import HTTPAdapter
from shapely import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree
from urllib3.util.retry import Retry

from cpd import config
from cpd.etl.descargas import SUFIJO_TEMPORAL, crear_sesion, guardar_meta
from cpd.etl.transporte import mas_cercano

log = logging.getLogger(__name__)

# --- Overpass -------------------------------------------------------------------------------------
#: Servidores públicos de Overpass: se prueban en orden hasta que uno responde.
ENDPOINTS_OVERPASS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
TIMEOUT_OVERPASS_S = 900
#: Pausa antes de cada consulta enviada, como piden los servidores públicos.
PAUSA_ENTRE_CONSULTAS_S = 15
#: Reintentos ante 429, 502 y 503 (también para POST). El 504 no se reintenta: es el tiempo de
#: Overpass agotado y repetir la misma consulta no sirve.
REINTENTOS_OVERPASS = 3
BACKOFF_OVERPASS_S = 15
CODIGOS_REINTENTO_OVERPASS = (429, 502, 503)
LICENCIA_OSM = (
    "ODbL 1.0: © colaboradores de OpenStreetMap (https://www.openstreetmap.org/copyright)"
)

_AREA_ESPANA = 'area["ISO3166-1"="ES"][admin_level=2]->.es;'
CONSULTAS: dict[str, str] = {
    "subestaciones": (
        f'[out:json][timeout:600];{_AREA_ESPANA}(node["power"="substation"](area.es);'
        'way["power"="substation"](area.es););out center tags;'
    ),
    "puertos": (
        f'[out:json][timeout:300];{_AREA_ESPANA}(way["landuse"="port"](area.es);'
        'relation["landuse"="port"](area.es);node["harbour"="yes"](area.es););out center tags;'
    ),
    "suelo_industrial": (
        f'[out:json][timeout:900];{_AREA_ESPANA}(way["landuse"="industrial"](area.es);'
        'relation["landuse"="industrial"](area.es););out geom;'
    ),
}
#: Si la consulta completa de suelo industrial falla (tiempo o memoria), se pide por comunidad.
CONSULTA_SUELO_POR_ZONA = (
    '[out:json][timeout:900];area["ISO3166-2"="{codigo}"]->.zona;'
    '(way["landuse"="industrial"](area.zona);relation["landuse"="industrial"](area.zona);'
    ");out geom;"
)
CODIGOS_ZONA_SUELO = [
    "ES-AN",
    "ES-AR",
    "ES-AS",
    "ES-IB",
    "ES-CN",
    "ES-CB",
    "ES-CL",
    "ES-CM",
    "ES-CT",
    "ES-EX",
    "ES-GA",
    "ES-RI",
    "ES-MD",
    "ES-MC",
    "ES-NC",
    "ES-PV",
    "ES-VC",
    "ES-CE",
    "ES-ML",
]

# --- Parámetros del cálculo ----------------------------------------------------------------------
#: Tensión mínima (V) para contar una subestación como de 220 kV y de 400 kV.
VOLTAJE_220KV_MIN_V = 220_000
VOLTAJE_400KV_MIN_V = 400_000
#: Puertos de recreo, clubes náuticos y marinas no son puertos de mercancías (texto sin tildes).
PATRON_PUERTOS_RECREATIVOS = "deportiv|nautic|marina|yate|club"
#: CRS de área igual (LAEA Europa): mantiene el área exacta también en Canarias.
CRS_AREA = "EPSG:3035"
CRS_GEOMETRIA = "EPSG:4326"
PORCENTAJE_MAX = 100.0
PAIS_LAU = "ES"
MIN_VERTICES_POLIGONO = 3
MIN_PUNTOS_LINEA = 2

_RE_VOLTAJE = re.compile(r"^\s*(?P<valor>\d+(?:\.\d+)?)[\s_]*(?P<kv>kv)?\s*$", re.IGNORECASE)
_RE_SEPARADOR_VOLTAJE = re.compile(r"[;:/,]")

COLUMNAS_SALIDA = [
    "codigo_ine",
    "dist_subestacion_220kv_km",
    "dist_subestacion_400kv_km",
    "dist_puerto_km",
    "pct_suelo_industrial",
]


class OverpassError(RuntimeError):
    """Ningún servidor de Overpass ha devuelto una respuesta válida para la consulta."""


# ---------------------------------------------------------------------------
# Descarga
# ---------------------------------------------------------------------------
def _sesion_overpass() -> requests.Session:
    """Sesión de ``descargas`` (User-Agent genérico, timeout) con reintentos también para POST."""
    sesion = crear_sesion(TIMEOUT_OVERPASS_S)
    politica = Retry(
        total=REINTENTOS_OVERPASS,
        backoff_factor=BACKOFF_OVERPASS_S,
        status_forcelist=CODIGOS_REINTENTO_OVERPASS,
        allowed_methods={"POST"},
        respect_retry_after_header=True,
    )
    sesion.mount("https://", HTTPAdapter(max_retries=politica))
    return sesion


def _validar_respuesta(cuerpo: bytes) -> None:
    """Comprueba que el cuerpo es JSON de Overpass y que no trae un error de ejecución."""
    datos = json.loads(cuerpo)
    if not isinstance(datos, dict) or not isinstance(datos.get("elements"), list):
        raise ValueError("la respuesta no es un JSON de Overpass con la clave 'elements'")
    aviso = str(datos.get("remark", ""))
    if "error" in aviso.lower():
        raise ValueError(f"Overpass informa de un error de ejecución: {aviso}")


def _consultar(sesion: requests.Session, consulta: str) -> bytes:
    """Envía la consulta al primer servidor de Overpass que responda con datos válidos."""
    errores: list[str] = []
    for endpoint in ENDPOINTS_OVERPASS:
        try:
            time.sleep(PAUSA_ENTRE_CONSULTAS_S)
            respuesta = sesion.post(endpoint, data={"data": consulta})
            respuesta.raise_for_status()
            _validar_respuesta(respuesta.content)
            return respuesta.content
        except (requests.RequestException, ValueError) as error:
            log.warning("Overpass %s no respondió bien: %s", endpoint, error)
            errores.append(f"{endpoint}: {error}")
    raise OverpassError("; ".join(errores))


def _guardar_consulta(sesion: requests.Session, consulta: str, destino: Path) -> Path:
    """Ejecuta la consulta y escribe la respuesta tal cual llega en ``destino`` (vía temporal)."""
    cuerpo = _consultar(sesion, consulta)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + SUFIJO_TEMPORAL)
    try:
        temporal.write_bytes(cuerpo)
        temporal.replace(destino)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
    return destino


def ruta_capa(nombre: str) -> Path:
    """Fichero JSON de una capa de OSM en la zona bruta (``<capa>_ES.json``)."""
    return config.RAW_DIR / "osm" / f"{nombre}_ES.json"


def _ruta_zona_suelo(codigo: str) -> Path:
    """JSON del suelo industrial de una comunidad o ciudad autónoma (descarga por trozos)."""
    return config.RAW_DIR / "osm" / "suelo_industrial_ES" / f"{codigo}.json"


def archivos_suelo_industrial() -> list[Path]:
    """JSON del suelo industrial ya descargados: el completo o, si no, los de todas las zonas."""
    completo = ruta_capa("suelo_industrial")
    if completo.exists():
        return [completo]
    zonas = [_ruta_zona_suelo(codigo) for codigo in CODIGOS_ZONA_SUELO]
    return zonas if all(z.exists() for z in zonas) else []


def _descargar_suelo(sesion: requests.Session) -> None:
    """Pide el suelo industrial de España de una vez o, si falla, comunidad a comunidad."""
    try:
        _guardar_consulta(sesion, CONSULTAS["suelo_industrial"], ruta_capa("suelo_industrial"))
        return
    except OverpassError as error:
        log.warning("Suelo industrial completo no disponible (%s): se pide por zonas", error)
    for codigo in CODIGOS_ZONA_SUELO:
        destino = _ruta_zona_suelo(codigo)
        if not destino.exists():
            _guardar_consulta(sesion, CONSULTA_SUELO_POR_ZONA.format(codigo=codigo), destino)


def descargar(forzar: bool = False) -> Path:
    """Descarga las capas de OSM que falten en ``data/raw/osm`` y devuelve esa carpeta.

    Es idempotente: una capa cuyo JSON ya existe no se vuelve a pedir, salvo con ``forzar``.
    """
    carpeta = config.RAW_DIR / "osm"
    pendientes = [n for n in ("subestaciones", "puertos") if forzar or not ruta_capa(n).exists()]
    suelo_pendiente = forzar or not archivos_suelo_industrial()
    if not pendientes and not suelo_pendiente:
        return carpeta
    with _sesion_overpass() as sesion:
        for nombre in pendientes:
            _guardar_consulta(sesion, CONSULTAS[nombre], ruta_capa(nombre))
        if suelo_pendiente:
            _descargar_suelo(sesion)
    guardar_meta(
        carpeta,
        fuente="osm",
        url=ENDPOINTS_OVERPASS[0],
        licencia=LICENCIA_OSM,
        descripcion="Subestaciones eléctricas, puertos y suelo industrial de España (OpenStreetMap)",
    )
    return carpeta


# ---------------------------------------------------------------------------
# Lectura de OSM
# ---------------------------------------------------------------------------
def _elementos(ruta: Path) -> list[dict[str, Any]]:
    """Lista ``elements`` de un JSON de Overpass guardado en la zona bruta."""
    return json.loads(ruta.read_bytes())["elements"]


def _centro(elemento: dict[str, Any]) -> tuple[float, float]:
    """Coordenadas del elemento: el nodo, el ``center`` de ``out center`` o el centro de ``bounds``."""
    if "lat" in elemento:
        return elemento["lat"], elemento["lon"]
    if "center" in elemento:
        return elemento["center"]["lat"], elemento["center"]["lon"]
    limites = elemento["bounds"]
    return (
        (limites["minlat"] + limites["maxlat"]) / 2,
        (limites["minlon"] + limites["maxlon"]) / 2,
    )


def leer_puntos(ruta: Path, etiquetas: Iterable[str] = ()) -> pd.DataFrame:
    """Elementos de una capa puntual como tabla ``osm_id | lat | lon`` más las etiquetas pedidas.

    Los elementos sin coordenadas utilizables se descartan.
    """
    etiquetas = list(etiquetas)
    filas = []
    for elemento in _elementos(ruta):
        try:
            lat, lon = _centro(elemento)
        except KeyError:
            continue
        tags = elemento.get("tags", {})
        filas.append(
            {"osm_id": elemento["id"], "lat": lat, "lon": lon}
            | {etiqueta: tags.get(etiqueta) for etiqueta in etiquetas}
        )
    return pd.DataFrame(filas, columns=["osm_id", "lat", "lon", *etiquetas])


# --- Voltaje y puertos ---
def voltaje_maximo_v(textos: pd.Series) -> pd.Series:
    """Voltaje máximo (V) de cada texto de OSM; NaN si no hay ningún valor numérico.

    El campo puede traer varios valores separados por ``;`` (también ``:``, ``/`` o ``,``) y, a
    veces, la unidad (``132_kv`` se interpreta como 132 000 V). Los valores sueltos son voltios.
    """

    def _maximo(texto: str) -> float:
        valores = []
        for trozo in _RE_SEPARADOR_VOLTAJE.split(texto):
            coincide = _RE_VOLTAJE.match(trozo)
            if coincide:
                valor = float(coincide["valor"])
                valores.append(valor * 1000 if coincide["kv"] else valor)
        return max(valores) if valores else float("nan")

    unicos = {t: _maximo(t) for t in textos.dropna().unique()}
    return textos.map(unicos).astype(float)


def _sin_tildes_minusculas(texto: pd.Series) -> pd.Series:
    """Texto en minúsculas y sin diacríticos (los nulos pasan a cadena vacía)."""
    return texto.fillna("").map(
        lambda t: "".join(
            c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c)
        )
    )


def excluir_puertos_recreativos(puertos: pd.DataFrame) -> pd.DataFrame:
    """Quita puertos deportivos, clubes náuticos y marinas por nombre; los sin nombre se quedan."""
    nombre = _sin_tildes_minusculas(puertos["name"])
    return puertos[~nombre.str.contains(PATRON_PUERTOS_RECREATIVOS, regex=True)]


# --- Geometría del suelo industrial ---
def _coordenadas(puntos: list[dict[str, float]]) -> list[tuple[float, float]]:
    """Pares (longitud, latitud) en el orden que usa shapely."""
    return [(punto["lon"], punto["lat"]) for punto in puntos]


def _arreglar(geometria: BaseGeometry) -> BaseGeometry | None:
    """Devuelve la geometría válida y no vacía; None si no queda nada utilizable."""
    if not geometria.is_valid:
        geometria = geometria.buffer(0)
    return None if geometria.is_empty else geometria


def _anillos_de_miembros(miembros: list[dict[str, Any]], rol: str) -> BaseGeometry | None:
    """Une los tramos de un rol (``outer`` o ``inner``) de una relación en áreas cerradas."""
    lineas = [
        LineString(_coordenadas(miembro["geometry"]))
        for miembro in miembros
        if miembro.get("type") == "way"
        and miembro.get("role") == rol
        and len(miembro.get("geometry", [])) >= MIN_PUNTOS_LINEA
    ]
    if not lineas:
        return None
    nodos = unary_union(lineas)
    partes = list(nodos.geoms) if hasattr(nodos, "geoms") else [nodos]
    anillos = list(polygonize(partes))
    return unary_union(anillos) if anillos else None


def geometria_osm(elemento: dict[str, Any]) -> BaseGeometry | None:
    """Área de un ``way`` o ``relation`` con ``out geom``; None si no es utilizable."""
    if elemento["type"] == "way":
        puntos = elemento.get("geometry", [])
        if len(puntos) < MIN_VERTICES_POLIGONO:
            return None
        return _arreglar(Polygon(_coordenadas(puntos)))
    if elemento["type"] != "relation":
        return None
    miembros = elemento.get("members", [])
    exteriores = _anillos_de_miembros(miembros, "outer")
    if exteriores is None:
        return None
    interiores = _anillos_de_miembros(miembros, "inner")
    return _arreglar(exteriores if interiores is None else exteriores.difference(interiores))


def leer_suelo_industrial(rutas: Iterable[Path]) -> gpd.GeoSeries:
    """Polígonos de suelo industrial de los JSON dados (EPSG:4326).

    Un mismo objeto puede caer en dos zonas vecinas: se conserva una sola vez. Los objetos sin
    geometría utilizable se descartan.
    """
    vistos: dict[tuple[str, int], BaseGeometry] = {}
    descartados = 0
    for ruta in rutas:
        for elemento in _elementos(ruta):
            clave = (elemento["type"], elemento["id"])
            if clave in vistos:
                continue
            geometria = geometria_osm(elemento)
            if geometria is None:
                descartados += 1
                continue
            vistos[clave] = geometria
    if descartados:
        log.warning("Suelo industrial: %d objetos sin geometría válida descartados", descartados)
    return gpd.GeoSeries(list(vistos.values()), crs=CRS_GEOMETRIA)


# ---------------------------------------------------------------------------
# Contornos municipales (GISCO)
# ---------------------------------------------------------------------------
def leer_contornos() -> gpd.GeoDataFrame:
    """Contorno de cada municipio de ``municipios.parquet`` (``codigo_ine | geometry``).

    Reutiliza :func:`cpd.etl.geometrias.leer_contornos_municipios` para que el suelo industrial
    se mida sobre los mismos polígonos que el mapa y el relieve. (El GISCO LAU 2024 real no trae
    ``LAU_ID``: el código sale de ``GISCO_ID``.)
    """
    from cpd.etl.geometrias import leer_contornos_municipios

    return leer_contornos_municipios()


# ---------------------------------------------------------------------------
# Cálculo
# ---------------------------------------------------------------------------
def porcentaje_suelo_industrial(
    municipios_m: gpd.GeoSeries, industrial_m: gpd.GeoSeries
) -> np.ndarray:
    """% de la superficie de cada municipio ocupada por suelo industrial (CRS métrico).

    Los polígonos industriales que se solapan se unen antes de medir (no se cuenta dos veces el
    mismo suelo) y solo se mide la parte que cae dentro del municipio.
    """
    muni = shapely.make_valid(municipios_m.to_numpy())
    industrial = shapely.make_valid(industrial_m.to_numpy())
    porcentaje = np.zeros(len(muni), dtype=np.float64)
    if len(industrial) == 0:
        return porcentaje
    indices_muni, indices_ind = STRtree(industrial).query(muni, predicate="intersects")
    if indices_muni.size == 0:
        return porcentaje
    orden = np.argsort(indices_muni, kind="stable")
    indices_muni, indices_ind = indices_muni[orden], indices_ind[orden]
    inicios = np.flatnonzero(np.r_[True, indices_muni[1:] != indices_muni[:-1]])
    for desde, hasta in zip(inicios, np.r_[inicios[1:], indices_muni.size], strict=True):
        pos = indices_muni[desde]
        union = shapely.union_all(industrial[indices_ind[desde:hasta]])
        porcentaje[pos] = 100.0 * shapely.intersection(union, muni[pos]).area / muni[pos].area
    return np.clip(porcentaje, 0.0, PORCENTAJE_MAX)


def pct_suelo_industrial_por_municipio(
    contornos: gpd.GeoDataFrame, industrial: gpd.GeoSeries
) -> pd.Series:
    """Serie ``codigo_ine → % de suelo industrial``, midiendo las áreas en ``CRS_AREA``."""
    porcentaje = porcentaje_suelo_industrial(
        contornos.geometry.to_crs(CRS_AREA), industrial.to_crs(CRS_AREA)
    )
    return pd.Series(porcentaje, index=contornos["codigo_ine"].to_numpy())


def distancias_infraestructura(
    municipios: pd.DataFrame, subestaciones: pd.DataFrame, puertos: pd.DataFrame
) -> pd.DataFrame:
    """Distancia (km) a la subestación de 220 y 400 kV y al puerto de mercancías más cercanos.

    ``subestaciones`` lleva ``lat``, ``lon`` y ``voltage``; ``puertos``, ``lat``, ``lon`` y
    ``name``. Los municipios llevan ``codigo_ine``, ``lat`` y ``lon``.
    """
    subestaciones = subestaciones.dropna(subset=["lat", "lon"])
    voltaje = voltaje_maximo_v(subestaciones["voltage"])
    destinos = {
        "dist_subestacion_220kv_km": subestaciones[voltaje >= VOLTAJE_220KV_MIN_V],
        "dist_subestacion_400kv_km": subestaciones[voltaje >= VOLTAJE_400KV_MIN_V],
        "dist_puerto_km": excluir_puertos_recreativos(puertos.dropna(subset=["lat", "lon"])),
    }
    salida = pd.DataFrame({"codigo_ine": municipios["codigo_ine"].to_numpy()})
    for columna, puntos in destinos.items():
        log.info("%s: %d destinos", columna, len(puntos))
        if puntos.empty:
            salida[columna] = np.nan
            continue
        salida[columna], _ = mas_cercano(municipios, puntos.reset_index(drop=True))
    return salida


def calcular(
    municipios: pd.DataFrame,
    subestaciones: pd.DataFrame,
    puertos: pd.DataFrame,
    pct_industrial: pd.Series,
) -> pd.DataFrame:
    """Une las distancias y el % de suelo industrial (municipios sin contorno quedan con NaN)."""
    tabla = distancias_infraestructura(municipios, subestaciones, puertos)
    tabla["pct_suelo_industrial"] = tabla["codigo_ine"].map(pct_industrial)
    return tabla[COLUMNAS_SALIDA]


@dataclass
class ResumenInfraestructura:
    municipios: int
    subestaciones: int
    subestaciones_220kv: int
    subestaciones_400kv: int
    puertos: int
    puertos_recreativos_excluidos: int
    poligonos_industriales: int
    municipios_con_suelo_industrial: int
    mediana_dist_220kv_km: float
    mediana_dist_400kv_km: float
    mediana_dist_puerto_km: float
    sin_contorno: int


def ejecutar() -> ResumenInfraestructura:
    """Descarga (si hace falta), calcula y guarda ``data/processed/infraestructura_municipios.parquet``.

    Necesita ``data/processed/municipios.parquet`` y ``data/raw/gisco/LAU_RG_01M_2024_4326.geojson``.
    """
    config.asegurar_directorios()
    descargar()
    municipios = pd.read_parquet(config.PROCESSED_DIR / "municipios.parquet")
    subestaciones = leer_puntos(ruta_capa("subestaciones"), ["voltage"])
    puertos = leer_puntos(ruta_capa("puertos"), ["name"])
    industrial = leer_suelo_industrial(archivos_suelo_industrial())
    contornos = leer_contornos()
    pct = pct_suelo_industrial_por_municipio(contornos, industrial)
    tabla = calcular(municipios, subestaciones, puertos, pct)
    tabla.to_parquet(config.PROCESSED_DIR / "infraestructura_municipios.parquet", index=False)
    voltaje = voltaje_maximo_v(subestaciones["voltage"])
    return ResumenInfraestructura(
        municipios=len(tabla),
        subestaciones=len(subestaciones),
        subestaciones_220kv=int((voltaje >= VOLTAJE_220KV_MIN_V).sum()),
        subestaciones_400kv=int((voltaje >= VOLTAJE_400KV_MIN_V).sum()),
        puertos=len(excluir_puertos_recreativos(puertos)),
        puertos_recreativos_excluidos=len(puertos) - len(excluir_puertos_recreativos(puertos)),
        poligonos_industriales=len(industrial),
        municipios_con_suelo_industrial=int((tabla["pct_suelo_industrial"] > 0).sum()),
        mediana_dist_220kv_km=round(float(tabla["dist_subestacion_220kv_km"].median()), 1),
        mediana_dist_400kv_km=round(float(tabla["dist_subestacion_400kv_km"].median()), 1),
        mediana_dist_puerto_km=round(float(tabla["dist_puerto_km"].median()), 1),
        sin_contorno=int(tabla["pct_suelo_industrial"].isna().sum()),
    )
