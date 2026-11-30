"""Indicadores territoriales de cada municipio: une las tablas de ``data/processed``.

Parte de ``municipios.parquet`` (8.132 filas, clave ``codigo_ine``) y añade, si existen, el
clima, el transporte, la conectividad, la infraestructura eléctrica y portuaria, el relieve,
la sismicidad, el agua y los datos por comunidad y provincia (renovables, salario, estudios,
precio del suelo). Las tablas que aún no se han generado se omiten con un aviso: la
puntuación trata sus dimensiones como pendientes y los costes usan sus valores de reserva.

Es la única entrada de la puntuación (``cpd.viabilidad``), los costes (``cpd.costes``), la
validación (``cpd.validacion``) y el dashboard: así todos ven los mismos datos.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from cpd import config

log = logging.getLogger(__name__)

CLAVE = "codigo_ine"

#: Tablas por municipio (una fila por ``codigo_ine``), en el orden en que se unen.
TABLAS_MUNICIPIO: tuple[str, ...] = (
    "clima_municipios",
    "transporte_municipios",
    "conectividad_municipios",
    "infraestructura_municipios",
    "relieve_municipios",
    "sismicidad_municipios",
    "agua_municipios",
)
#: Tablas por comunidad autónoma (clave ``codigo_ccaa``).
TABLAS_CCAA: tuple[str, ...] = ("renovables_ccaa", "socioeconomia_ccaa")
#: Tabla por provincia (clave ``cpro``).
TABLA_PROVINCIA = "precio_suelo_provincia"
#: Precio del agua nacional por año (``anio``, ``precio_agua_eur_m3``).
TABLA_PRECIO_AGUA = "precio_agua"


def _leer(nombre: str, carpeta: Path) -> pd.DataFrame | None:
    ruta = carpeta / f"{nombre}.parquet"
    if not ruta.exists():
        log.warning("Sin %s: sus indicadores quedan pendientes", ruta.name)
        return None
    return pd.read_parquet(ruta)


def _unir(base: pd.DataFrame, tabla: pd.DataFrame, clave: str, nombre: str) -> pd.DataFrame:
    """Une sin duplicar columnas: las que ya están en ``base`` (salvo la clave) se descartan."""
    if tabla[clave].duplicated().any():
        raise ValueError(f"{nombre}: la clave {clave} está repetida")
    nuevas = [c for c in tabla.columns if c == clave or c not in base.columns]
    return base.merge(tabla[nuevas], on=clave, how="left")


def unir_indicadores(
    municipios: pd.DataFrame,
    por_municipio: dict[str, pd.DataFrame],
    por_ccaa: dict[str, pd.DataFrame] | None = None,
    por_provincia: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Une las tablas a la de municipios (función pura, sin leer archivos).

    Returns:
        Una fila por municipio de ``municipios``, en el mismo orden.

    Raises:
        ValueError: si una clave está repetida o la unión cambia el número de filas.
    """
    tabla = municipios.copy()
    tabla[CLAVE] = tabla[CLAVE].astype(str).str.zfill(5)
    for nombre, otra in por_municipio.items():
        otra = otra.assign(**{CLAVE: otra[CLAVE].astype(str).str.zfill(5)})
        tabla = _unir(tabla, otra, CLAVE, nombre)
    for nombre, otra in (por_ccaa or {}).items():
        tabla = _unir(tabla, otra.drop(columns=["anio"], errors="ignore"), "codigo_ccaa", nombre)
    if por_provincia is not None:
        tabla = _unir(
            tabla,
            por_provincia.drop(columns=["provincia"], errors="ignore"),
            "cpro",
            TABLA_PROVINCIA,
        )
    if len(tabla) != len(municipios):
        raise ValueError(
            f"La unión cambia el número de municipios: {len(municipios)} → {len(tabla)}"
        )
    return tabla


def cargar_indicadores(carpeta: Path | None = None) -> pd.DataFrame:
    """Tabla de indicadores de todos los municipios a partir de ``data/processed``."""
    carpeta = carpeta or config.PROCESSED_DIR
    municipios = _leer("municipios", carpeta)
    if municipios is None:
        raise FileNotFoundError(
            "Falta municipios.parquet: ejecuta primero `python -m cpd descargar`"
        )
    por_municipio = {n: t for n in TABLAS_MUNICIPIO if (t := _leer(n, carpeta)) is not None}
    por_ccaa = {n: t for n in TABLAS_CCAA if (t := _leer(n, carpeta)) is not None}
    tabla = unir_indicadores(municipios, por_municipio, por_ccaa, _leer(TABLA_PROVINCIA, carpeta))
    agua = _leer(TABLA_PRECIO_AGUA, carpeta)
    if agua is not None and len(agua):
        # Precio nacional (INE): el último año publicado vale para todos los municipios.
        tabla["precio_agua_eur_m3"] = float(agua.sort_values("anio")["precio_agua_eur_m3"].iloc[-1])
    return tabla
