"""Ingesta del precio del suelo urbano por provincia (Ministerio de Vivienda y Agenda Urbana).

Descarga el xls «Precio medio del metro cuadrado de suelo urbano por comunidades autónomas y
provincias» (series trimestrales) a `data/bronze/suelo_precio/` tal cual llega y genera una tabla
mínima en parquet con el precio medio del último año completo. No hay fuente abierta de suelo
industrial ni de alquiler: solo se obtiene tipo `urbano` y operación `compra`.

Leer xls (formato antiguo) requiere la librería `xlrd`, que se importa al leer el fichero.
"""

import logging
import re
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import NOMBRE_META, descargar_fichero, guardar_meta

logger = logging.getLogger(__name__)

NOMBRE_CONFIG = "fuentes/suelo_precio"
NOMBRE_CARPETA = "suelo_precio"
COLUMNAS = ["cod_territorial", "nivel", "eur_m2", "anio", "tipo", "operacion", "fuente"]
FORMATO_ANIO = re.compile(r"A.o\s*(\d{4})")
DECIMALES_PRECIO = 2

Config = dict[str, Any]
Filas = list[list[Any]]


def descargar(forzar: bool = False) -> Path:
    """Descarga el xls de precios de suelo y escribe el parquet; devuelve la carpeta de bronze.

    Es idempotente: si el xls, el parquet y el `_meta.json` existen, no hace nada salvo con
    `forzar`. Prueba primero la URL oficial y, si falla, la copia de respaldo de la config.
    """
    cfg = cargar_yaml(NOMBRE_CONFIG)
    carpeta = rutas.BRONZE / NOMBRE_CARPETA
    ruta_xls = carpeta / cfg["nombre_fichero"]
    ruta_parquet = carpeta / cfg["nombre_parquet"]
    if not forzar and all(r.exists() for r in (ruta_xls, ruta_parquet, carpeta / NOMBRE_META)):
        return carpeta
    url = _obtener_xls(cfg, ruta_xls, forzar)
    df = tabla_precios(_leer_filas(ruta_xls, cfg["hoja"]), cfg)
    df.to_parquet(ruta_parquet, index=False)
    anio = int(df["anio"].iloc[0])
    guardar_meta(
        carpeta,
        fuente=cfg["fuente"],
        url=url,
        licencia=cfg["licencia"],
        descripcion=f"{cfg['descripcion']}. Año {anio}. Solo suelo urbano y compra.",
        filas=len(df),
    )
    logger.info("suelo_precio: %d provincias, año %d, desde %s", len(df), anio, url)
    return carpeta


def _obtener_xls(cfg: Config, destino: Path, forzar: bool) -> str:
    """Descarga el xls de la URL oficial o, si falla, del respaldo; devuelve la URL usada."""
    try:
        descargar_fichero(cfg["url_oficial"], destino, forzar=forzar)
        return str(cfg["url_oficial"])
    except requests.RequestException as error:
        logger.warning("URL oficial no disponible (%s); se usa la copia de respaldo", error)
    descargar_fichero(cfg["url_respaldo"], destino, forzar=True)
    return str(cfg["url_respaldo"])


def _leer_filas(ruta: Path, hoja: int) -> Filas:
    """Lee una hoja de un xls como lista de filas (requiere `xlrd`)."""
    try:
        import xlrd  # noqa: PLC0415
    except ImportError as error:
        raise ImportError("Leer el xls del Ministerio requiere la librería 'xlrd'") from error
    libro = xlrd.open_workbook(str(ruta))
    pagina = libro.sheet_by_index(hoja)
    return [pagina.row_values(i) for i in range(pagina.nrows)]


def normalizar_nombre(texto: str) -> str:
    """Minúsculas, sin tildes ni espacios sobrantes: clave para buscar la provincia."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return sin_tildes.strip().lower()


def _columnas_ultimo_anio_completo(filas: Filas, cfg: Config) -> tuple[int, list[int]]:
    """Año más reciente con todos sus trimestres publicados y las columnas de esos trimestres."""
    cabecera = filas[cfg["fila_anios"]]
    etiquetas = filas[cfg["fila_trimestres"]]
    completos: dict[int, list[int]] = {}
    for columna, valor in enumerate(cabecera):
        coincidencia = FORMATO_ANIO.search(str(valor))
        if not coincidencia:
            continue
        rango = range(columna, columna + cfg["trimestres_por_anio"])
        publicadas = [c for c in rango if c < len(etiquetas) and str(etiquetas[c]).strip()]
        if len(publicadas) == cfg["trimestres_por_anio"]:
            completos[int(coincidencia.group(1))] = publicadas
    if not completos:
        raise ValueError("El xls de suelo no tiene ningún año completo en la fila de cabecera")
    anio = max(completos)
    return anio, completos[anio]


def _media_trimestres(fila: list[Any], columnas: list[int], minimo: int) -> float | None:
    """Media de los trimestres numéricos de la fila; None si hay menos de `minimo`."""
    valores = [float(fila[c]) for c in columnas if isinstance(fila[c], int | float)]
    if len(valores) < minimo:
        return None
    return round(sum(valores) / len(valores), DECIMALES_PRECIO)


def tabla_precios(filas: Filas, cfg: Config) -> pd.DataFrame:
    """Tabla provincial (cod_territorial, nivel, eur_m2, anio, tipo, operacion, fuente).

    Usa el último año completo y descarta las filas que no son provincia (total nacional,
    cabeceras de comunidad autónoma) y las provincias con pocos trimestres válidos.
    """
    anio, columnas = _columnas_ultimo_anio_completo(filas, cfg)
    resultado: list[dict[str, Any]] = []
    for fila in filas[cfg["primera_fila_datos"] :]:
        nombre = fila[cfg["columna_nombre"]]
        codigo = cfg["provincias"].get(normalizar_nombre(str(nombre)))
        precio = _media_trimestres(fila, columnas, cfg["trimestres_minimos_validos"])
        if codigo is None or precio is None:
            continue
        resultado.append(
            {
                "cod_territorial": codigo,
                "nivel": cfg["nivel"],
                "eur_m2": precio,
                "anio": anio,
                "tipo": cfg["tipo"],
                "operacion": cfg["operacion"],
                "fuente": cfg["fuente"],
            }
        )
    if not resultado:
        raise ValueError("El xls de suelo no contiene ninguna provincia reconocible")
    return pd.DataFrame(resultado, columns=COLUMNAS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    descargar()
