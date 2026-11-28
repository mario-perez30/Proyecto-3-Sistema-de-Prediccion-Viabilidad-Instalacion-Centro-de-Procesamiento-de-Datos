"""Modelo digital del terreno (MDT) para calcular pendientes: Copernicus DEM GLO-90 en AWS.

Descarga las teselas de 1°×1° que cubren la península, Baleares, Canarias, Ceuta y Melilla.
Las teselas que no existen en el bucket (mar) devuelven 404 y se marcan como no disponibles.
Es reanudable: una tesela ya descargada no vuelve a pedirse, y el índice `teselas.parquet`
solo se escribe al terminar, así que una ejecución interrumpida se completa en la siguiente.
"""

import logging
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import descargar_fichero, guardar_meta

NOMBRE_FUENTE = "mdt"
CONFIG_FUENTE = f"fuentes/{NOMBRE_FUENTE}"
CARPETA_FUENTE = rutas.BRONZE / NOMBRE_FUENTE
NOMBRE_INDICE = "teselas.parquet"
CODIGO_NO_EXISTE = 404
FORMATO_LOG = "%(asctime)s %(levelname)s %(name)s: %(message)s"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Tesela:
    """Tesela de 1°×1° identificada por su esquina inferior-izquierda (sur y oeste) en grados."""

    latitud_sur: int
    longitud_oeste: int

    @property
    def celda(self) -> str:
        """Código de la celda tal como aparece en el nombre del fichero, p. ej. `N40_00_W004_00`."""
        hemisferio_ns = "N" if self.latitud_sur >= 0 else "S"
        hemisferio_ew = "E" if self.longitud_oeste >= 0 else "W"
        return (
            f"{hemisferio_ns}{abs(self.latitud_sur):02d}_00_"
            f"{hemisferio_ew}{abs(self.longitud_oeste):03d}_00"
        )


def teselas_de_cobertura(cobertura: dict[str, int]) -> list[Tesela]:
    """Lista las teselas cuya esquina inferior-izquierda cae en la cobertura configurada.

    Los límites de la cobertura son inclusivos por abajo y exclusivos por arriba.
    """
    latitudes = range(cobertura["latitud_min"], cobertura["latitud_max"])
    longitudes = range(cobertura["longitud_min"], cobertura["longitud_max"])
    return [Tesela(lat, lon) for lat in latitudes for lon in longitudes]


def clave_tesela(plantilla_clave: str, tesela: Tesela) -> str:
    """Clave del objeto en el bucket, que es también el nombre de la carpeta y del `.tif`."""
    return plantilla_clave.format(celda=tesela.celda)


def url_tesela(url_base: str, clave: str) -> str:
    """URL del `.tif` de una tesela: `<base>/<clave>/<clave>.tif`."""
    return f"{url_base.rstrip('/')}/{clave}/{clave}.tif"


def descargar(forzar: bool = False) -> Path:
    """Descarga las teselas del MDT que cubren España y escribe `_meta.json` e `teselas.parquet`.

    Si el índice ya existe y `forzar` es falso, no hace ninguna petición.
    Devuelve la carpeta bronze.
    """
    indice = CARPETA_FUENTE / NOMBRE_INDICE
    if indice.exists() and not forzar:
        logger.info("MDT ya descargado en %s", CARPETA_FUENTE)
        return CARPETA_FUENTE
    parametros = cargar_yaml(CONFIG_FUENTE)
    teselas = teselas_de_cobertura(parametros["cobertura"])
    registros = _descargar_teselas(
        teselas,
        carpeta=CARPETA_FUENTE,
        url_base=parametros["url_base"],
        plantilla_clave=parametros["plantilla_clave"],
        paralelismo=parametros["paralelismo"],
        forzar=forzar,
    )
    tabla = pd.DataFrame(registros)
    tabla.to_parquet(indice, index=False)
    disponibles = int(tabla["disponible"].sum())
    guardar_meta(
        CARPETA_FUENTE,
        fuente=NOMBRE_FUENTE,
        url=parametros["url_base"],
        licencia=parametros["licencia"],
        descripcion=(
            f"{parametros['descripcion']}. {disponibles} teselas disponibles de {len(teselas)} "
            "candidatas; cada .tif es una tesela de 1°×1° (el índice es teselas.parquet)"
        ),
        filas=disponibles,
    )
    logger.info("MDT: %d teselas disponibles de %d candidatas", disponibles, len(teselas))
    return CARPETA_FUENTE


def _descargar_teselas(
    teselas: Iterable[Tesela],
    *,
    carpeta: Path,
    url_base: str,
    plantilla_clave: str,
    paralelismo: int,
    forzar: bool,
) -> list[dict[str, Any]]:
    """Descarga en paralelo las teselas indicadas y devuelve un registro por tesela."""
    tareas = list(teselas)
    descargar_una = partial(
        _descargar_una_tesela,
        carpeta=carpeta,
        url_base=url_base,
        plantilla_clave=plantilla_clave,
        forzar=forzar,
    )
    with ThreadPoolExecutor(max_workers=paralelismo) as grupo:
        return list(grupo.map(descargar_una, tareas))


def _descargar_una_tesela(
    tesela: Tesela,
    *,
    carpeta: Path,
    url_base: str,
    plantilla_clave: str,
    forzar: bool,
) -> dict[str, Any]:
    """Descarga una tesela; si el bucket responde 404 la marca como no disponible (mar)."""
    clave = clave_tesela(plantilla_clave, tesela)
    url = url_tesela(url_base, clave)
    registro: dict[str, Any] = {
        "celda": tesela.celda,
        "latitud_sur": tesela.latitud_sur,
        "longitud_oeste": tesela.longitud_oeste,
        "url": url,
        "disponible": True,
    }
    try:
        descargar_fichero(url, carpeta / f"{clave}.tif", forzar=forzar)
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code != CODIGO_NO_EXISTE:
            raise
        logger.debug("Tesela %s no existe en el bucket (mar)", tesela.celda)
        registro["disponible"] = False
    return registro


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format=FORMATO_LOG)
    descargar()
