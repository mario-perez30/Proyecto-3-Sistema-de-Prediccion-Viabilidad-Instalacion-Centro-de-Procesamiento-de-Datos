"""Construye el Data Warehouse DuckDB desde cero: dimensiones, hechos y comprobaciones.

Las tablas se cargan con ``read_parquet`` sobre la capa silver (indicadores y geo) y bronze
(REE y PeeringDB). Punto de entrada: ``uv run python -m p3_planificacion_cpd.almacen``.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.almacen import cpd
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.limpieza.ccaa import CODIGOS_CCAA

LOG = logging.getLogger(__name__)

ESQUEMA = Path(__file__).with_name("esquema.sql")
NOMBRE_CONFIG = "almacen"
SUFIJO_TEMPORAL = ".tmp.duckdb"
COLUMNA_CLAVE = "cod_ine"
# Columnas de silver/indicadores.parquet que son atributos de dimensión, no hechos.
COLUMNAS_DIMENSION_MUNICIPIO = [
    "nombre",
    "cod_provincia",
    "provincia",
    "cod_ccaa_ine",
    "superficie_km2",
    "lon",
    "lat",
]
TABLAS = [
    "dim_ccaa",
    "dim_provincia",
    "dim_municipio",
    "dim_tiempo",
    "hecho_indicadores_municipio",
    "hecho_precio_electrico_diario",
    "hecho_demanda_diaria",
    "hecho_cpd_existente",
]
# (tabla hija, columna, tabla padre, columna) de cada clave foránea declarada en esquema.sql.
RELACIONES = (
    ("dim_provincia", "cod_ccaa_ine", "dim_ccaa", "cod_ccaa_ine"),
    ("dim_municipio", "cod_provincia", "dim_provincia", "cod_provincia"),
    ("dim_municipio", "cod_ccaa_ine", "dim_ccaa", "cod_ccaa_ine"),
    ("hecho_indicadores_municipio", COLUMNA_CLAVE, "dim_municipio", COLUMNA_CLAVE),
    ("hecho_precio_electrico_diario", "fecha", "dim_tiempo", "fecha"),
    ("hecho_demanda_diaria", "fecha", "dim_tiempo", "fecha"),
    ("hecho_cpd_existente", COLUMNA_CLAVE, "dim_municipio", COLUMNA_CLAVE),
)


@dataclass(frozen=True)
class Fuentes:
    """Ficheros de entrada del almacén. Por defecto son los de silver y bronze."""

    indicadores: Path
    municipios_geo: Path
    precios: Path
    demanda: Path
    facilities: Path


def fuentes_por_defecto() -> Fuentes:
    """Rutas de las fuentes del pipeline (silver e ingesta de REE y PeeringDB)."""
    return Fuentes(
        indicadores=rutas.SILVER / "indicadores.parquet",
        municipios_geo=rutas.SILVER / "geo" / "municipios.parquet",
        precios=rutas.BRONZE / "ree" / "precios_diarios.parquet",
        demanda=rutas.BRONZE / "ree" / "demanda_diaria.parquet",
        facilities=rutas.BRONZE / "peeringdb" / "facilities.parquet",
    )


def construir_almacen(
    destino: Path = rutas.ALMACEN, fuentes: Fuentes | None = None
) -> dict[str, int]:
    """Recrea ``destino`` desde cero y devuelve el número de filas de cada tabla.

    La base se escribe en un fichero temporal y solo reemplaza a la anterior si toda la carga
    y las comprobaciones terminan bien. Así, una ejecución fallida no deja una base a medias.
    """
    entradas = fuentes if fuentes is not None else fuentes_por_defecto()
    cfg = cargar_yaml(NOMBRE_CONFIG)
    temporal = destino.with_name(destino.stem + SUFIJO_TEMPORAL)
    destino.parent.mkdir(parents=True, exist_ok=True)
    _eliminar_base(temporal)
    con = duckdb.connect(str(temporal))
    try:
        _cargar(con, entradas, cfg)
        filas = _contar_filas(con)
    except Exception:
        con.close()
        _eliminar_base(temporal)
        raise
    con.close()
    _eliminar_base(destino)
    os.replace(temporal, destino)
    return filas


def _eliminar_base(ruta: Path) -> None:
    """Borra una base DuckDB y su WAL si existen."""
    ruta.unlink(missing_ok=True)
    ruta.with_name(ruta.name + ".wal").unlink(missing_ok=True)


def _cargar(con: duckdb.DuckDBPyConnection, entradas: Fuentes, cfg: dict[str, Any]) -> None:
    """Crea el esquema, carga dimensiones y hechos y comprueba las claves foráneas."""
    con.execute(ESQUEMA.read_text(encoding="utf-8"))
    _cargar_dimensiones(con, entradas, cfg)
    _cargar_hechos(con, entradas)
    huerfanos = {clave: n for clave, n in contar_huerfanos(con).items() if n}
    if huerfanos:
        raise ValueError(f"Claves foráneas con huérfanos: {huerfanos}")


def _cargar_dimensiones(con: duckdb.DuckDBPyConnection, f: Fuentes, cfg: dict[str, Any]) -> None:
    """Dimensiones de CCAA, provincia, municipio y tiempo."""
    _cargar_ccaa(con, cfg["ccaa_nombres"])
    con.execute(
        "INSERT INTO dim_provincia "
        "SELECT DISTINCT cod_provincia, provincia, cod_ccaa_ine FROM read_parquet(?)",
        [str(f.indicadores)],
    )
    con.execute(
        "INSERT INTO dim_municipio "
        "SELECT cod_ine, nombre, cod_provincia, provincia, cod_ccaa_ine, superficie_km2, lon, lat "
        "FROM read_parquet(?)",
        [str(f.indicadores)],
    )
    _cargar_tiempo(con, f)


def pares_ccaa(nombres: dict[str, str]) -> list[tuple[str, str]]:
    """Pares (código, nombre) de las 19 CCAA; ValueError si faltan o sobran códigos."""
    codigos = set(nombres)
    if codigos != set(CODIGOS_CCAA):
        faltan = sorted(set(CODIGOS_CCAA) - codigos)
        sobran = sorted(codigos - set(CODIGOS_CCAA))
        raise ValueError(
            f"ccaa_nombres de config/almacen.yaml debe tener los códigos {CODIGOS_CCAA}; "
            f"faltan {faltan} y sobran {sobran}"
        )
    return [(codigo, nombres[codigo]) for codigo in CODIGOS_CCAA]


def _cargar_ccaa(con: duckdb.DuckDBPyConnection, nombres: dict[str, str]) -> None:
    """Inserta la dimensión de comunidades y ciudades autónomas."""
    con.executemany("INSERT INTO dim_ccaa VALUES (?, ?)", pares_ccaa(nombres))


def _cargar_tiempo(con: duckdb.DuckDBPyConnection, f: Fuentes) -> None:
    """Un día por fila desde la primera hasta la última fecha de las series de REE."""
    rango = con.execute(
        "SELECT min(fecha), max(fecha) FROM ("
        "SELECT CAST(fecha AS DATE) AS fecha FROM read_parquet(?) "
        "UNION ALL SELECT CAST(fecha AS DATE) FROM read_parquet(?))",
        [str(f.precios), str(f.demanda)],
    ).fetchone()
    if rango is None or rango[0] is None:
        raise ValueError("Las series de REE no tienen fechas: no se puede generar dim_tiempo")
    con.execute(
        "INSERT INTO dim_tiempo "
        "SELECT CAST(d AS DATE), year(d), month(d), day(d), quarter(d), isodow(d) "
        "FROM generate_series(?::DATE, ?::DATE, INTERVAL 1 DAY) AS t(d)",
        list(rango),
    )


def _cargar_hechos(con: duckdb.DuckDBPyConnection, f: Fuentes) -> None:
    """Hechos de municipio, REE, y CPD existentes."""
    _cargar_indicadores(con, f.indicadores)
    con.execute(
        "INSERT INTO hecho_precio_electrico_diario "
        "SELECT CAST(fecha AS DATE), tipo_precio, precio_eur_mwh, intervalos FROM read_parquet(?)",
        [str(f.precios)],
    )
    con.execute(
        "INSERT INTO hecho_demanda_diaria SELECT CAST(fecha AS DATE), demanda_mwh "
        "FROM read_parquet(?)",
        [str(f.demanda)],
    )
    _cargar_cpd(con, f)


def _cargar_indicadores(con: duckdb.DuckDBPyConnection, ruta: Path) -> None:
    """Indicadores por municipio, sin los atributos que ya están en dim_municipio.

    Se comprueba que las columnas del parquet y del hecho coinciden, porque ``BY NAME``
    rellenaría con NULL una columna que faltara en la fuente.
    """
    esperadas = _columnas_tabla(con, "hecho_indicadores_municipio")
    presentes = _columnas_parquet(con, ruta) - set(COLUMNAS_DIMENSION_MUNICIPIO)
    if esperadas != presentes:
        raise ValueError(
            f"Las columnas de {ruta.name} no coinciden con hecho_indicadores_municipio: "
            f"faltan {sorted(esperadas - presentes)}, sobran {sorted(presentes - esperadas)}"
        )
    excluidas = ", ".join(COLUMNAS_DIMENSION_MUNICIPIO)
    con.execute(
        f"INSERT INTO hecho_indicadores_municipio BY NAME "
        f"SELECT * EXCLUDE ({excluidas}) FROM read_parquet(?)",
        [str(ruta)],
    )


def _cargar_cpd(con: duckdb.DuckDBPyConnection, f: Fuentes) -> None:
    """CPD de PeeringDB con su municipio, comprobado contra el recuento de silver."""
    municipios = cpd.leer_municipios_geo(f.municipios_geo)
    instalaciones = pd.read_parquet(f.facilities)
    asignadas = cpd.asignar_cod_ine(instalaciones, municipios)
    recuento_silver = pd.read_parquet(f.indicadores, columns=[COLUMNA_CLAVE, cpd.COLUMNA_CUENTA])
    cpd.verificar_contra_silver(asignadas, recuento_silver)
    con.register("cpd_asignadas", asignadas)
    con.execute(
        "INSERT INTO hecho_cpd_existente "
        "SELECT id, nombre, cod_ine, lat, lon, organizacion FROM cpd_asignadas"
    )
    con.unregister("cpd_asignadas")


def _columnas_tabla(con: duckdb.DuckDBPyConnection, tabla: str) -> set[str]:
    """Nombres de las columnas de una tabla de la base."""
    filas = con.execute(
        "SELECT column_name FROM duckdb_columns() WHERE table_name = ?", [tabla]
    ).fetchall()
    return {fila[0] for fila in filas}


def _columnas_parquet(con: duckdb.DuckDBPyConnection, ruta: Path) -> set[str]:
    """Nombres de las columnas de un fichero Parquet."""
    consulta = con.execute("SELECT * FROM read_parquet(?) LIMIT 0", [str(ruta)])
    return {columna[0] for columna in consulta.description}


def contar_huerfanos(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Filas hijas con clave no nula que no existe en la tabla padre, por relación."""
    resultado: dict[str, int] = {}
    for hija, columna_hija, padre, columna_padre in RELACIONES:
        consulta = (
            f"SELECT count(*) FROM {hija} h WHERE h.{columna_hija} IS NOT NULL "
            f"AND NOT EXISTS (SELECT 1 FROM {padre} p WHERE p.{columna_padre} = h.{columna_hija})"
        )
        clave = f"{hija}.{columna_hija} -> {padre}.{columna_padre}"
        resultado[clave] = int(con.execute(consulta).fetchone()[0])
    return resultado


def _contar_filas(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Número de filas de cada tabla del esquema."""
    return {
        tabla: int(con.execute(f"SELECT count(*) FROM {tabla}").fetchone()[0]) for tabla in TABLAS
    }


def main() -> None:
    """Construye ``data/almacen.duckdb`` y registra las filas de cada tabla."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    filas = construir_almacen()
    for tabla, total in filas.items():
        LOG.info("%s: %d filas", tabla, total)
    LOG.info("Almacén escrito en %s", rutas.ALMACEN)
