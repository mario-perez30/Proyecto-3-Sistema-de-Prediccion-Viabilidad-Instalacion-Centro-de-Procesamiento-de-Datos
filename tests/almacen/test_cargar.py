"""Construcción del almacén: filas, idempotencia, claves foráneas y comprobaciones de carga."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from p3_planificacion_cpd.almacen.cargar import (
    RELACIONES,
    TABLAS,
    Fuentes,
    construir_almacen,
    contar_huerfanos,
    pares_ccaa,
)
from p3_planificacion_cpd.almacen.consultas import abrir_almacen
from p3_planificacion_cpd.limpieza.ccaa import CODIGOS_CCAA

FILAS_ESPERADAS = {
    "dim_ccaa": 19,
    "dim_provincia": 3,
    "dim_municipio": 5,
    "dim_tiempo": 6,
    "hecho_indicadores_municipio": 5,
    "hecho_precio_electrico_diario": 6,
    "hecho_demanda_diaria": 6,
    "hecho_cpd_existente": 5,
}


def _filas_por_tabla(ruta: Path) -> dict[str, int]:
    """Número de filas de cada tabla del almacén en ``ruta``."""
    con = duckdb.connect(str(ruta), read_only=True)
    try:
        return {
            tabla: con.execute(f"SELECT count(*) FROM {tabla}").fetchone()[0] for tabla in TABLAS
        }
    finally:
        con.close()


def test_cada_tabla_recibe_las_filas_de_sus_fuentes(almacen_sintetico: Path) -> None:
    # Arrange: la base sintética la construye el fixture del módulo

    # Act
    filas = _filas_por_tabla(almacen_sintetico)

    # Assert
    assert filas == FILAS_ESPERADAS


def test_devuelve_el_recuento_por_tabla_al_construir(
    tmp_path: Path, fuentes_sinteticas: Fuentes
) -> None:
    # Arrange
    destino = tmp_path / "almacen.duckdb"

    # Act
    filas = construir_almacen(destino, fuentes_sinteticas)

    # Assert
    assert filas == FILAS_ESPERADAS


def test_reconstruir_sobre_una_base_existente_da_el_mismo_resultado(
    tmp_path: Path, fuentes_sinteticas: Fuentes
) -> None:
    # Arrange
    destino = tmp_path / "almacen.duckdb"
    primera = construir_almacen(destino, fuentes_sinteticas)

    # Act
    segunda = construir_almacen(destino, fuentes_sinteticas)

    # Assert
    assert segunda == primera
    assert sorted(p.name for p in tmp_path.iterdir()) == ["almacen.duckdb"]


def test_conserva_la_base_anterior_si_la_carga_falla(
    tmp_path: Path, fuentes_sinteticas: Fuentes
) -> None:
    # Arrange: una base válida y unas fuentes rotas (las instalaciones no existen)
    destino = tmp_path / "almacen.duckdb"
    construir_almacen(destino, fuentes_sinteticas)
    rotas = replace(fuentes_sinteticas, facilities=tmp_path / "no_existe.parquet")

    # Act
    with pytest.raises(FileNotFoundError):
        construir_almacen(destino, rotas)

    # Assert
    assert _filas_por_tabla(destino) == FILAS_ESPERADAS
    assert sorted(p.name for p in tmp_path.iterdir()) == ["almacen.duckdb"]


def test_rechaza_una_fuente_con_columnas_que_no_son_del_hecho(
    tmp_path: Path, fuentes_sinteticas: Fuentes
) -> None:
    # Arrange: el indicador nuevo no tiene columna en el esquema
    indicadores = pd.read_parquet(fuentes_sinteticas.indicadores)
    indicadores["indicador_nuevo"] = 1.0
    ruta = tmp_path / "indicadores.parquet"
    indicadores.to_parquet(ruta, index=False)
    fuentes = replace(fuentes_sinteticas, indicadores=ruta)

    # Act / Assert
    with pytest.raises(ValueError, match="indicador_nuevo"):
        construir_almacen(tmp_path / "almacen.duckdb", fuentes)


def test_declara_las_claves_foraneas_del_esquema(almacen_sintetico: Path) -> None:
    # Arrange
    con = duckdb.connect(str(almacen_sintetico), read_only=True)

    # Act
    declaradas = con.execute(
        "SELECT count(*) FROM duckdb_constraints() WHERE constraint_type = 'FOREIGN KEY'"
    ).fetchone()[0]
    con.close()

    # Assert
    assert declaradas == len(RELACIONES)


def test_no_hay_huerfanos_en_ninguna_clave_foranea(almacen_sintetico: Path) -> None:
    # Arrange
    con = abrir_almacen(almacen_sintetico)

    # Act
    huerfanos = contar_huerfanos(con)
    con.close()

    # Assert
    assert huerfanos == {clave: 0 for clave in huerfanos}


def test_cada_codigo_de_municipio_aparece_una_sola_vez(almacen_sintetico: Path) -> None:
    # Arrange
    con = abrir_almacen(almacen_sintetico)

    # Act
    distintos, total = con.execute(
        "SELECT count(DISTINCT cod_ine), count(*) FROM dim_municipio"
    ).fetchone()
    con.close()

    # Assert
    assert distintos == total == FILAS_ESPERADAS["dim_municipio"]


def test_dim_tiempo_cubre_el_rango_de_las_series_ree(almacen_sintetico: Path) -> None:
    # Arrange
    con = abrir_almacen(almacen_sintetico)

    # Act
    primera, ultima = con.execute("SELECT min(fecha), max(fecha) FROM dim_tiempo").fetchone()
    lunes = con.execute(
        "SELECT anio, mes, trimestre, dia_semana FROM dim_tiempo WHERE fecha = DATE '2024-12-30'"
    ).fetchone()
    con.close()

    # Assert
    assert str(primera) == "2024-12-29"
    assert str(ultima) == "2025-01-03"
    assert lunes == (2024, 12, 4, 1)  # ISO: 2024-12-30 es lunes


def test_pares_ccaa_devuelve_las_19_comunidades_en_orden() -> None:
    # Arrange
    nombres = {codigo: f"CCAA {codigo}" for codigo in CODIGOS_CCAA}

    # Act
    pares = pares_ccaa(nombres)

    # Assert
    assert [codigo for codigo, _ in pares] == list(CODIGOS_CCAA)


def test_pares_ccaa_rechaza_una_comunidad_sin_nombre() -> None:
    # Arrange
    nombres = {codigo: f"CCAA {codigo}" for codigo in CODIGOS_CCAA[:-1]}

    # Act / Assert
    with pytest.raises(ValueError, match="faltan"):
        pares_ccaa(nombres)
