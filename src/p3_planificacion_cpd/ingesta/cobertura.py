"""Ingesta de la cobertura de banda ancha por municipio.

Fuente: informe anual «Cobertura de banda ancha en España» de la Secretaría de Estado de
Telecomunicaciones e Infraestructuras Digitales. Se guarda el XLSX original en
`data/bronze/cobertura/` y una tabla Parquet larga sin limpiar (`cod_ine`, `anio` y los
porcentajes de hogares con FTTH, 100 Mbps y 1 Gbps).
"""

import logging
import re
from pathlib import Path
from typing import Any

import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import descargar_fichero, guardar_meta

logger = logging.getLogger(__name__)

FUENTE = "cobertura"
CONFIG_FUENTE = "fuentes/cobertura"
COLUMNA_ANIO = "anio"
COLUMNA_CODIGO = "cod_ine"


def descargar(forzar: bool = False) -> Path:
    """Descarga el XLSX de cobertura y escribe la tabla Parquet municipal.

    Es idempotente: si el XLSX, el Parquet y `_meta.json` ya existen y `forzar` es falso,
    no hace peticiones. Devuelve la carpeta `data/bronze/cobertura/`.
    """
    config = cargar_yaml(CONFIG_FUENTE)
    carpeta = rutas.BRONZE / FUENTE
    ruta_xlsx = carpeta / config["ficheros"]["xlsx"]
    ruta_tabla = carpeta / config["ficheros"]["tabla"]
    ruta_meta = carpeta / "_meta.json"
    if not forzar and ruta_xlsx.exists() and ruta_tabla.exists() and ruta_meta.exists():
        return carpeta

    descargar_fichero(config["url_xlsx"], ruta_xlsx, forzar=forzar)
    tabla = construir_tabla(ruta_xlsx, config)
    tabla.to_parquet(ruta_tabla, index=False)

    guardar_meta(
        carpeta,
        fuente=FUENTE,
        url=config["url_xlsx"],
        licencia=config["licencia"],
        descripcion=config["descripcion"],
        filas=len(tabla),
    )
    logger.info(
        "Cobertura: %d filas, %d municipios, años %s",
        len(tabla),
        tabla[COLUMNA_CODIGO].nunique(),
        sorted(tabla[COLUMNA_ANIO].unique()),
    )
    return carpeta


def construir_tabla(ruta_xlsx: Path, config: dict[str, Any]) -> pd.DataFrame:
    """Lee la hoja municipal del XLSX y devuelve una tabla larga `cod_ine, anio, pct_*`.

    Los códigos INE se conservan como texto de 5 dígitos. Los valores no se limpian.
    Falla si la hoja no tiene la columna del código o falta algún indicador.
    """
    hoja = pd.read_excel(
        ruta_xlsx,
        sheet_name=config["hoja_municipios"],
        dtype={config["columna_codigo_ine"]: str},
    )
    return tabla_larga(hoja, config)


def tabla_larga(hoja: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    """Pasa la hoja ancha (una columna por indicador y año) a formato largo."""
    columna_codigo = config["columna_codigo_ine"]
    if columna_codigo not in hoja.columns:
        raise ValueError(f"La hoja no tiene la columna '{columna_codigo}'")
    codigos = hoja[columna_codigo].astype(str).str.zfill(config["longitud_codigo_ine"])
    por_anio = _columnas_por_anio(list(hoja.columns), config)

    bloques = []
    for anio, columnas in sorted(por_anio.items()):
        bloque = pd.DataFrame({COLUMNA_CODIGO: codigos, COLUMNA_ANIO: anio})
        for indicador, columna in columnas.items():
            bloque[indicador] = hoja[columna].to_numpy()
        bloques.append(bloque)
    if not bloques:
        raise ValueError("No se ha encontrado ninguna columna de indicador con año")
    return pd.concat(bloques, ignore_index=True)


def _columnas_por_anio(columnas: list[Any], config: dict[str, Any]) -> dict[int, dict[str, Any]]:
    """Agrupa las columnas de la hoja por año según el prefijo de cada indicador.

    Solo se admiten los años para los que existen todos los indicadores de la config.
    """
    patron = re.compile(config["patron_anio"])
    indicadores: dict[str, str] = config["indicadores"]
    por_anio: dict[int, dict[str, Any]] = {}
    for columna in columnas:
        normalizada = " ".join(str(columna).lower().split())
        coincidencia = patron.search(normalizada)
        if coincidencia is None:
            continue
        for indicador, prefijo in indicadores.items():
            if normalizada.startswith(prefijo):
                por_anio.setdefault(int(coincidencia.group(1)), {})[indicador] = columna
    completos = {a: c for a, c in por_anio.items() if set(c) == set(indicadores)}
    if not completos:
        raise ValueError(f"Faltan indicadores {sorted(indicadores)} en las cabeceras de la hoja")
    return completos


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    descargar()
