"""Ingesta de estrés hídrico por subcuenca en España (WRI Aqueduct 4.0) hacia bronze.

Descarga el ZIP global de Aqueduct 4.0 (CC BY 4.0) tal cual llega a `data/bronze/agua/` y
extrae solo las filas de España del CSV de línea base anual a `aqueduct_subcuencas_espana.parquet`,
sin limpiar. No asigna demarcaciones hidrográficas: la capa oficial de demarcaciones no se
pudo descargar (ver `config/fuentes/agua.yaml`, sección `provincias_demarcacion`).

Punto de entrada: ``uv run python -m p3_planificacion_cpd.ingesta.agua``.
"""

import csv
import io
import logging
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import descargar_fichero, guardar_meta

logger = logging.getLogger(__name__)

FUENTE = "agua"
CONFIG_FUENTE = "fuentes/agua"
CAMPO_PAIS = "gid_0"
CODIFICACION_CSV = "utf-8-sig"
CLAVE_PROVINCIAS = "provincias_demarcacion"
CODIGOS_PROVINCIA_ESPERADOS = 52


def descargar(forzar: bool = False, carpeta: Path | None = None) -> Path:
    """Descarga el ZIP de Aqueduct 4.0 y genera la tabla de subcuencas de España.

    Es idempotente: si la tabla ya existe y `forzar` es falso, no hace peticiones. Escribe
    `_meta.json` en la carpeta. Devuelve la ruta del Parquet generado.
    """
    config = cargar_yaml(CONFIG_FUENTE)
    carpeta = carpeta or rutas.BRONZE / FUENTE
    tabla = carpeta / config["nombre_tabla"]
    if tabla.exists() and not forzar:
        logger.info("La tabla de agua ya existe; no se descarga de nuevo: %s", tabla)
        return tabla

    ruta_zip = descargar_fichero(config["url"], carpeta / config["nombre_zip"], forzar=forzar)
    filas = leer_subcuencas_pais(ruta_zip, config)
    filas.to_parquet(tabla, index=False)
    guardar_meta(
        carpeta,
        fuente=config["fuente"],
        url=config["url"],
        licencia=config["licencia"],
        descripcion=config["descripcion"],
        filas=len(filas),
    )
    return tabla


def leer_subcuencas_pais(ruta_zip: Path, config: dict[str, Any]) -> pd.DataFrame:
    """Lee el CSV baseline anual dentro del ZIP y devuelve solo las filas del país configurado.

    Las columnas se conservan como texto tal cual aparecen en la fuente (sin convertir
    `valor_ausente`). Lanza ValueError si falta alguna columna configurada.
    """
    columnas: list[str] = config["columnas"]
    codigo_pais: str = config["codigo_pais"]
    with zipfile.ZipFile(ruta_zip) as archivo, archivo.open(config["miembro_csv"]) as fichero:
        lector = csv.DictReader(io.TextIOWrapper(fichero, encoding=CODIFICACION_CSV, newline=""))
        _validar_cabecera(lector.fieldnames or [], columnas + [CAMPO_PAIS])
        registros = [
            [fila[columna] for columna in columnas]
            for fila in lector
            if fila[CAMPO_PAIS] == codigo_pais
        ]
    logger.info("Aqueduct: %d subcuencas de %s", len(registros), codigo_pais)
    return pd.DataFrame(registros, columns=columnas, dtype=object)


def demarcacion_por_provincia(config: dict[str, Any] | None = None) -> dict[str, str]:
    """Devuelve la demarcación principal de cada provincia (código INE de 2 dígitos).

    Es una aproximación documentada en `config/fuentes/agua.yaml`. Lanza ValueError si el mapa
    no tiene exactamente las 52 provincias o si alguna entrada no indica demarcación.
    """
    config = config or cargar_yaml(CONFIG_FUENTE)
    provincias: dict[str, dict[str, str]] = config[CLAVE_PROVINCIAS]
    if len(provincias) != CODIGOS_PROVINCIA_ESPERADOS:
        raise ValueError(
            f"Se esperaban {CODIGOS_PROVINCIA_ESPERADOS} provincias y hay {len(provincias)}"
        )
    sin_demarcacion = [
        codigo for codigo, datos in provincias.items() if not datos.get("demarcacion")
    ]
    if sin_demarcacion:
        raise ValueError(f"Provincias sin demarcación: {', '.join(sin_demarcacion)}")
    return {codigo: datos["demarcacion"] for codigo, datos in provincias.items()}


def _validar_cabecera(cabecera: list[str], requeridas: list[str]) -> None:
    """Comprueba que el CSV contiene todas las columnas requeridas."""
    faltan = [columna for columna in requeridas if columna not in cabecera]
    if faltan:
        raise ValueError(f"Faltan columnas en el CSV de Aqueduct: {', '.join(faltan)}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logger.info("Tabla de agua generada en %s", descargar())
