"""Ingesta de PeeringDB: centros de datos (facilities) y puntos neutros (IXP) de España.

Se descargan las respuestas JSON de la API pública tal cual llegan a `data/bronze/peeringdb/`
y se generan dos tablas Parquet sin limpiar: `facilities.parquet` (los CPD existentes, para
el modelo de validación M4) y `ix.parquet` (los IXP con la ubicación de sus facilities).
"""

import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pandas as pd
import requests

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import crear_sesion, descargar_fichero, guardar_meta

logger = logging.getLogger(__name__)

FUENTE = "peeringdb"
CONFIG_FUENTE = "fuentes/peeringdb"
CLAVE_DATOS = "data"
INDENTACION_JSON = 2


def descargar(forzar: bool = False) -> Path:
    """Descarga facilities, IXP y su ubicación (ixfac) y escribe las tablas Parquet.

    Es idempotente: si ya están todos los ficheros y `forzar` es falso, no hace peticiones.
    Devuelve la carpeta `data/bronze/peeringdb/`.
    """
    config = cargar_yaml(CONFIG_FUENTE)
    carpeta = rutas.BRONZE / FUENTE
    rutas_ficheros = _rutas_ficheros(carpeta, config)
    if not forzar and all(ruta.exists() for ruta in rutas_ficheros.values()):
        return carpeta

    fac_json = descargar_fichero(
        _url_recurso(config, "facilities"), rutas_ficheros["facilities_json"], forzar=forzar
    )
    ix_json = descargar_fichero(
        _url_recurso(config, "ix"), rutas_ficheros["ix_json"], forzar=forzar
    )
    ixfac_json = _descargar_ixfac(config, _ids_ix(ix_json), rutas_ficheros["ixfac_json"], forzar)

    facilities = construir_facilities(_registros(fac_json))
    ix = construir_ix(_registros(ix_json), _ixfac_por_ix(ixfac_json), facilities)
    facilities.to_parquet(rutas_ficheros["facilities_parquet"], index=False)
    ix.to_parquet(rutas_ficheros["ix_parquet"], index=False)

    guardar_meta(
        carpeta,
        fuente=FUENTE,
        url=" ; ".join(
            [
                _url_recurso(config, "facilities"),
                _url_recurso(config, "ix"),
                f"{config['url_base']}/{config['recursos']['ixfac']}?ix_id=<id>",
            ]
        ),
        licencia=config["licencia"],
        descripcion=config["descripcion"],
        filas=len(facilities) + len(ix),
    )
    logger.info("PeeringDB: %d facilities y %d IXP", len(facilities), len(ix))
    return carpeta


def construir_facilities(registros: list[dict[str, Any]]) -> pd.DataFrame:
    """Convierte los registros de `api/fac` en una tabla de facilities.

    Columnas: id, nombre, ciudad, lat, lon y organización.

    Las facilities sin coordenadas conservan lat y lon nulas.
    """
    filas = [
        {
            "id": registro["id"],
            "nombre": registro.get("name"),
            "ciudad": registro.get("city"),
            "lat": registro.get("latitude"),
            "lon": registro.get("longitude"),
            "organizacion": registro.get("org_name"),
        }
        for registro in registros
    ]
    return pd.DataFrame(filas, columns=["id", "nombre", "ciudad", "lat", "lon", "organizacion"])


def construir_ix(
    registros_ix: list[dict[str, Any]],
    ixfac_por_ix: dict[int, list[dict[str, Any]]],
    facilities: pd.DataFrame,
) -> pd.DataFrame:
    """Une cada IXP con la ubicación de sus facilities.

    La lat y la lon de cada IXP son la media de las coordenadas de sus facilities.

    Las facilities de `ixfac` que no aparecen en `facilities` se ignoran.
    """
    coordenadas = facilities.set_index("id")[["lat", "lon"]]
    filas = []
    for registro in registros_ix:
        ix_id = registro["id"]
        coords = _coordenadas_de_ixfac(ixfac_por_ix.get(ix_id, []), coordenadas)
        filas.append(
            {
                "ix_id": ix_id,
                "nombre": registro.get("name"),
                "ciudad": registro.get("city"),
                "lat": coords["lat"].mean() if not coords.empty else None,
                "lon": coords["lon"].mean() if not coords.empty else None,
                "n_facilities_con_coordenadas": len(coords),
            }
        )
    return pd.DataFrame(
        filas,
        columns=["ix_id", "nombre", "ciudad", "lat", "lon", "n_facilities_con_coordenadas"],
    )


def _coordenadas_de_ixfac(
    registros_ixfac: list[dict[str, Any]], coordenadas: pd.DataFrame
) -> pd.DataFrame:
    """Devuelve las coordenadas de las facilities de un IXP que tienen lat y lon."""
    ids_fac = [
        registro["fac_id"]
        for registro in registros_ixfac
        if registro.get("fac_id") in coordenadas.index
    ]
    subconjunto = coordenadas.loc[ids_fac].dropna()
    return subconjunto


def _rutas_ficheros(carpeta: Path, config: dict[str, Any]) -> dict[str, Path]:
    """Asocia cada clave de `ficheros` de la config con su ruta bajo `carpeta`."""
    return {clave: carpeta / nombre for clave, nombre in config["ficheros"].items()}


def _url_recurso(config: dict[str, Any], recurso: str, **parametros: Any) -> str:
    """Compone la URL de un recurso de la API; sin parámetros filtra por el país de la config."""
    base = f"{config['url_base']}/{config['recursos'][recurso]}"
    consulta = parametros if parametros else {"country": config["pais"]}
    return f"{base}?{urlencode(consulta)}"


def _ids_ix(ix_json: Path) -> list[int]:
    """Lee los identificadores de los IXP del fichero bronze de `api/ix`."""
    return [int(registro["id"]) for registro in _registros(ix_json)]


def _descargar_ixfac(
    config: dict[str, Any], ix_ids: list[int], destino: Path, forzar: bool
) -> Path:
    """Descarga `api/ixfac?ix_id=...` de cada IXP y guarda un único JSON indexado por id."""
    if destino.exists() and not forzar:
        return destino
    sesion = crear_sesion()
    respuestas: dict[str, Any] = {}
    with sesion:
        for ix_id in ix_ids:
            url = _url_recurso(config, "ixfac", ix_id=ix_id)
            respuestas[str(ix_id)] = _pedir_json(sesion, url)
    destino.write_text(
        json.dumps(respuestas, ensure_ascii=False, indent=INDENTACION_JSON) + "\n",
        encoding="utf-8",
    )
    return destino


def _pedir_json(sesion: requests.Session, url: str) -> Any:
    """Pide una URL de la API y devuelve su JSON validando que contenga la clave `data`."""
    respuesta = sesion.get(url)
    respuesta.raise_for_status()
    cuerpo = respuesta.json()
    if not isinstance(cuerpo, dict) or CLAVE_DATOS not in cuerpo:
        raise ValueError(f"Respuesta de PeeringDB sin clave '{CLAVE_DATOS}': {url}")
    return cuerpo


def _registros(ruta: Path) -> list[dict[str, Any]]:
    """Lee un JSON de la API (`{"data": [...]}`) y devuelve su lista de registros."""
    cuerpo = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(cuerpo, dict) or not isinstance(cuerpo.get(CLAVE_DATOS), list):
        raise ValueError(f"{ruta} no tiene la forma esperada de la API de PeeringDB")
    return cuerpo[CLAVE_DATOS]


def _ixfac_por_ix(ruta: Path) -> dict[int, list[dict[str, Any]]]:
    """Indexa las respuestas de `ixfac` por el identificador del IXP."""
    crudo = json.loads(ruta.read_text(encoding="utf-8"))
    return {int(ix_id): respuesta[CLAVE_DATOS] for ix_id, respuesta in crudo.items()}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    descargar()
