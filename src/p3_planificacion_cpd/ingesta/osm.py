"""Infraestructuras de OpenStreetMap para la viabilidad de cada CPD, vía Overpass API.

Capas: subestaciones eléctricas, salidas de autopista, aeropuertos, puertos y suelo industrial.
Cada consulta se guarda tal cual llega (JSON) en `data/bronze/osm/`; las capas se tabulan en
Parquet y el suelo industrial en GeoParquet con su geometría.
Las consultas van de una en una, con una pausa antes de cada envío, como piden los servidores
públicos de Overpass.
"""

import json
import logging
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from shapely import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union
from urllib3.util.retry import Retry

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import SUFIJO_TEMPORAL, crear_sesion, guardar_meta

NOMBRE_FUENTE = "osm"
CONFIG_FUENTE = f"fuentes/{NOMBRE_FUENTE}"
CARPETA_FUENTE = rutas.BRONZE / NOMBRE_FUENTE
NOMBRE_SUELO = "suelo_industrial"
COLUMNAS_PUNTO = ["osm_id", "tipo", "lat", "lon"]
CRS_GEOMETRIA = "EPSG:4326"
TIPO_ELEMENTO_CON_GEOMETRIA = "way"
TIPO_ELEMENTO_RELACION = "relation"
ROL_EXTERIOR = "outer"
ROL_INTERIOR = "inner"
MIN_VERTICES_POLIGONO = 3
MIN_PUNTOS_LINEA = 2
FORMATO_LOG = "%(asctime)s %(levelname)s %(name)s: %(message)s"

logger = logging.getLogger(__name__)


class OverpassError(RuntimeError):
    """Ningún endpoint de Overpass devolvió una respuesta válida para la consulta."""


def descargar(forzar: bool = False) -> Path:
    """Descarga las capas de OSM sobre España y escribe sus JSON, Parquet y `_meta.json`.

    Cada capa se pide con una consulta propia y se salta si su JSON ya existe, salvo que
    `forzar` sea verdadero. Devuelve la carpeta bronze de OSM.
    """
    parametros = cargar_yaml(CONFIG_FUENTE)
    sesion = _sesion_overpass(parametros["reintentos"])
    CARPETA_FUENTE.mkdir(parents=True, exist_ok=True)
    capas_puntos = {
        nombre: capa for nombre, capa in parametros["capas"].items() if nombre != NOMBRE_SUELO
    }
    for nombre, capa in capas_puntos.items():
        _guardar_si_falta(sesion, capa["consulta"], _ruta_json(nombre), forzar, parametros)
    archivos_suelo = _descargar_suelo_industrial(sesion, parametros, forzar)

    filas_por_capa = {
        nombre: _tabular_puntos(
            _ruta_json(nombre), _ruta_parquet(nombre), parametros["tags_utiles"]
        )
        for nombre in capas_puntos
    }
    filas_por_capa[NOMBRE_SUELO] = _tabular_suelo(
        archivos_suelo, _ruta_parquet(NOMBRE_SUELO), parametros["tags_utiles"]
    )
    guardar_meta(
        CARPETA_FUENTE,
        fuente=NOMBRE_FUENTE,
        url=parametros["endpoints"][0],
        licencia=parametros["licencia"],
        descripcion=_descripcion(parametros["descripcion"], filas_por_capa),
        filas=sum(filas_por_capa.values()),
    )
    logger.info("OSM: %s", filas_por_capa)
    return CARPETA_FUENTE


def _ruta_json(nombre: str) -> Path:
    """Fichero JSON original de una capa dentro de la carpeta bronze de OSM."""
    return CARPETA_FUENTE / f"{nombre}.json"


def _ruta_parquet(nombre: str) -> Path:
    """Versión tabular de una capa dentro de la carpeta bronze de OSM."""
    return CARPETA_FUENTE / f"{nombre}.parquet"


def _ruta_trozo(codigo: str) -> Path:
    """JSON de un trozo del suelo industrial (una comunidad autónoma o ciudad autónoma)."""
    return CARPETA_FUENTE / NOMBRE_SUELO / f"{codigo}.json"


def _sesion_overpass(reintentos: dict[str, Any]) -> requests.Session:
    """Sesión con reintentos también para POST, que es como se envían las consultas Overpass."""
    sesion = crear_sesion()
    politica = Retry(
        total=reintentos["total"],
        backoff_factor=reintentos["backoff_factor"],
        status_forcelist=reintentos["codigos_estado"],
        allowed_methods={"POST"},
        respect_retry_after_header=True,
    )
    adaptador = HTTPAdapter(max_retries=politica)
    sesion.mount("https://", adaptador)
    return sesion


def _guardar_si_falta(
    sesion: requests.Session,
    consulta: str,
    destino: Path,
    forzar: bool,
    parametros: dict[str, Any],
) -> None:
    """Ejecuta la consulta y guarda la respuesta en `destino`, salvo que exista y no se fuerce."""
    if destino.exists() and not forzar:
        logger.info("Ya descargado: %s", destino.name)
        return
    _guardar_consulta(sesion, consulta, destino, parametros)


def _guardar_consulta(
    sesion: requests.Session, consulta: str, destino: Path, parametros: dict[str, Any]
) -> None:
    """Ejecuta la consulta y escribe el cuerpo tal cual llega en `destino` (vía temporal)."""
    cuerpo = _consultar(sesion, consulta, parametros)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + SUFIJO_TEMPORAL)
    try:
        temporal.write_bytes(cuerpo)
        temporal.replace(destino)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise


def _consultar(sesion: requests.Session, consulta: str, parametros: dict[str, Any]) -> bytes:
    """Envía la consulta al primer endpoint de Overpass que responda con datos válidos."""
    errores: list[str] = []
    for endpoint in parametros["endpoints"]:
        try:
            return _enviar_consulta(sesion, endpoint, consulta, parametros)
        except (requests.RequestException, ValueError) as error:
            logger.warning("Overpass %s no respondió bien: %s", endpoint, error)
            errores.append(f"{endpoint}: {error}")
    raise OverpassError("; ".join(errores))


def _enviar_consulta(
    sesion: requests.Session,
    endpoint: str,
    consulta: str,
    parametros: dict[str, Any],
) -> bytes:
    """Espera la pausa configurada, hace el POST y valida el JSON de la respuesta."""
    time.sleep(parametros["pausa_entre_consultas_segundos"])
    respuesta = sesion.post(
        endpoint,
        data={"data": consulta},
        timeout=parametros["timeout_segundos"],
    )
    respuesta.raise_for_status()
    _validar_respuesta(respuesta.content)
    return respuesta.content


def _validar_respuesta(cuerpo: bytes) -> None:
    """Comprueba que el cuerpo es JSON de Overpass y que no trae un error de ejecución."""
    datos = json.loads(cuerpo)
    if not isinstance(datos, dict) or not isinstance(datos.get("elements"), list):
        raise ValueError("la respuesta no es un JSON de Overpass con la clave 'elements'")
    aviso = str(datos.get("remark", ""))
    if "error" in aviso.lower():
        raise ValueError(f"Overpass informa de un error de ejecución: {aviso}")


def _descargar_suelo_industrial(
    sesion: requests.Session, parametros: dict[str, Any], forzar: bool
) -> list[Path]:
    """Descarga el suelo industrial de España de una vez o, si falla, comunidad a comunidad.

    Devuelve los ficheros JSON a tabular: el completo o un fichero por trozo.
    """
    suelo = parametros["capas"][NOMBRE_SUELO]
    completo = _ruta_json(NOMBRE_SUELO)
    if not forzar:
        ya_descargado = _suelo_ya_descargado(completo, suelo["trozos"]["codigos"])
        if ya_descargado:
            return ya_descargado
    try:
        _guardar_consulta(sesion, suelo["consulta"], completo, parametros)
        return [completo]
    except OverpassError as error:
        logger.warning("Suelo industrial completo no disponible (%s): se pide por trozos", error)
        completo.unlink(missing_ok=True)
    codigos = suelo["trozos"]["codigos"]
    for codigo in codigos:
        consulta_trozo = suelo["trozos"]["plantilla"].format(codigo=codigo)
        _guardar_si_falta(sesion, consulta_trozo, _ruta_trozo(codigo), forzar, parametros)
    return [_ruta_trozo(codigo) for codigo in codigos]


def _suelo_ya_descargado(completo: Path, codigos: list[str]) -> list[Path] | None:
    """Devuelve los JSON del suelo industrial si ya están todos en bronze; si no, None."""
    if completo.exists():
        return [completo]
    trozos = [_ruta_trozo(codigo) for codigo in codigos]
    if all(trozo.exists() for trozo in trozos):
        return trozos
    return None


def _tabular_puntos(origen: Path, destino: Path, etiquetas: list[str]) -> int:
    """Escribe en Parquet una capa de elementos puntuales (nodos o centros) y devuelve sus filas."""
    elementos = _leer_elementos(origen)
    tabla = pd.DataFrame(
        [_fila_punto(elemento, etiquetas) for elemento in elementos],
        columns=COLUMNAS_PUNTO + etiquetas,
    )
    tabla.to_parquet(destino, index=False)
    return len(tabla)


def _tabular_suelo(origenes: Iterable[Path], destino: Path, etiquetas: list[str]) -> int:
    """Escribe en GeoParquet el suelo industrial de todos los JSON y devuelve sus filas.

    Un mismo objeto puede caer en dos comunidades vecinas: se conserva una sola vez.
    """
    registros: dict[tuple[str, int], tuple[dict[str, Any], BaseGeometry]] = {}
    descartados = 0
    for origen in origenes:
        for elemento in _leer_elementos(origen):
            clave = (elemento["type"], elemento["id"])
            if clave in registros:
                continue
            geometria = _geometria(elemento)
            if geometria is None:
                descartados += 1
                continue
            registros[clave] = (_fila_punto(elemento, etiquetas), geometria)
    if descartados:
        logger.warning("Suelo industrial: %d objetos sin geometría válida descartados", descartados)
    filas = [fila for fila, _ in registros.values()]
    geometrias = gpd.GeoSeries(
        [geometria for _, geometria in registros.values()], crs=CRS_GEOMETRIA
    )
    tabla = gpd.GeoDataFrame(
        pd.DataFrame(filas, columns=COLUMNAS_PUNTO + etiquetas),
        geometry=geometrias,
    )
    tabla.to_parquet(destino, index=False)
    return len(tabla)


def _leer_elementos(origen: Path) -> list[dict[str, Any]]:
    """Lee la lista `elements` de un JSON de Overpass guardado en bronze."""
    datos = json.loads(origen.read_bytes())
    return datos["elements"]


def _fila_punto(elemento: dict[str, Any], etiquetas: list[str]) -> dict[str, Any]:
    """Fila tabular de un elemento: identificador, tipo, centro y las etiquetas pedidas."""
    lat, lon = _centro(elemento)
    etiquetas_elemento = elemento.get("tags", {})
    return {
        "osm_id": elemento["id"],
        "tipo": elemento["type"],
        "lat": lat,
        "lon": lon,
        **{etiqueta: etiquetas_elemento.get(etiqueta) for etiqueta in etiquetas},
    }


def _centro(elemento: dict[str, Any]) -> tuple[float, float]:
    """Coordenadas del elemento: el nodo, el `center` de `out center` o el centro de `bounds`."""
    if "lat" in elemento:
        return elemento["lat"], elemento["lon"]
    if "center" in elemento:
        return elemento["center"]["lat"], elemento["center"]["lon"]
    limites = elemento["bounds"]
    return (
        (limites["minlat"] + limites["maxlat"]) / 2,
        (limites["minlon"] + limites["maxlon"]) / 2,
    )


def _geometria(elemento: dict[str, Any]) -> BaseGeometry | None:
    """Área de un `way` o `relation` con `out geom`; None si su geometría no es utilizable."""
    if elemento["type"] == TIPO_ELEMENTO_CON_GEOMETRIA:
        return _poligono(elemento.get("geometry", []))
    if elemento["type"] == TIPO_ELEMENTO_RELACION:
        return _multipoligono(elemento.get("members", []))
    return None


def _poligono(puntos: list[dict[str, float]]) -> BaseGeometry | None:
    """Polígono a partir de los vértices de un way cerrado; None si tiene menos de 3 vértices."""
    if len(puntos) < MIN_VERTICES_POLIGONO:
        return None
    poligono = Polygon(_coordenadas(puntos))
    return _arreglar(poligono)


def _multipoligono(miembros: list[dict[str, Any]]) -> BaseGeometry | None:
    """Multipolígono de una relación: anillos exteriores menos los interiores (huecos)."""
    exteriores = _poligonos_de_anillos(miembros, ROL_EXTERIOR)
    if exteriores is None:
        return None
    interiores = _poligonos_de_anillos(miembros, ROL_INTERIOR)
    if interiores is None:
        return _arreglar(exteriores)
    return _arreglar(exteriores.difference(interiores))


def _poligonos_de_anillos(miembros: list[dict[str, Any]], rol: str) -> BaseGeometry | None:
    """Une los tramos de un rol (`outer` o `inner`) en anillos cerrados y los convierte en área."""
    lineas = [
        LineString(_coordenadas(miembro["geometry"]))
        for miembro in miembros
        if miembro.get("type") == TIPO_ELEMENTO_CON_GEOMETRIA
        and miembro.get("role") == rol
        and len(miembro.get("geometry", [])) >= MIN_PUNTOS_LINEA
    ]
    if not lineas:
        return None
    anillos = list(polygonize(_partes(unary_union(lineas))))
    if not anillos:
        return None
    return unary_union(anillos)


def _partes(geometria: BaseGeometry) -> list[BaseGeometry]:
    """Partes de una geometría multiparte, o la propia geometría si es simple."""
    return list(geometria.geoms) if hasattr(geometria, "geoms") else [geometria]


def _coordenadas(puntos: list[dict[str, float]]) -> list[tuple[float, float]]:
    """Pares (longitud, latitud) en el orden que usa shapely."""
    return [(punto["lon"], punto["lat"]) for punto in puntos]


def _arreglar(geometria: BaseGeometry) -> BaseGeometry | None:
    """Devuelve la geometría válida y no vacía; None si no queda nada utilizable."""
    if not geometria.is_valid:
        geometria = geometria.buffer(0)
    return None if geometria.is_empty else geometria


def _descripcion(descripcion_base: str, filas_por_capa: dict[str, int]) -> str:
    """Descripción para `_meta.json` con las filas de cada capa."""
    detalle = ", ".join(f"{capa}={filas}" for capa, filas in filas_por_capa.items())
    return f"{descripcion_base}. Filas por capa: {detalle}"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format=FORMATO_LOG)
    descargar()
