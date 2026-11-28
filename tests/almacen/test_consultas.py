"""Consultas de ejemplo del almacén, sobre la base sintética del fixture."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

from p3_planificacion_cpd.almacen.consultas import (
    abrir_almacen,
    indicadores_disponibles,
    indicadores_medios_por_ccaa,
    municipios_con_cpd,
    precio_medio_anual,
    top_municipios,
)


@pytest.fixture
def con(almacen_sintetico: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    """Conexión de solo lectura a la base sintética, cerrada al terminar el test."""
    conexion = abrir_almacen(almacen_sintetico)
    yield conexion
    conexion.close()


def test_top_municipios_ordena_de_mayor_a_menor(con: duckdb.DuckDBPyConnection) -> None:
    # Arrange: población a 50 km (6 M, 4 M, 3 M, 1 M, 0,5 M)

    # Act
    ranking = top_municipios(con, "poblacion_50km", n=3)

    # Assert
    assert list(ranking["cod_ine"]) == ["28001", "28002", "08001"]
    assert list(ranking.columns) == ["cod_ine", "nombre", "provincia", "valor"]


def test_top_municipios_puede_ordenar_de_menor_a_mayor(con: duckdb.DuckDBPyConnection) -> None:
    # Act
    ranking = top_municipios(con, "poblacion_50km", n=1, descendente=False)

    # Assert
    assert list(ranking["cod_ine"]) == ["35001"]


def test_top_municipios_sin_n_usa_el_valor_de_config(con: duckdb.DuckDBPyConnection) -> None:
    # Act: la configuración pide 10 y hay 5 municipios con dato
    ranking = top_municipios(con, "pct_renovable")

    # Assert
    assert len(ranking) == 5


def test_top_municipios_rechaza_un_indicador_que_no_existe(con: duckdb.DuckDBPyConnection) -> None:
    # Arrange: un nombre con SQL dentro no debe llegar a la consulta

    # Act / Assert
    with pytest.raises(ValueError, match="desconocidos"):
        top_municipios(con, "poblacion_50km; DROP TABLE dim_municipio")


def test_indicadores_disponibles_excluyen_la_clave(con: duckdb.DuckDBPyConnection) -> None:
    # Act
    indicadores = indicadores_disponibles(con)

    # Assert
    assert "cod_ine" not in indicadores
    assert "pct_renovable" in indicadores
    assert "nombre" not in indicadores  # atributo de dim_municipio, no hecho


def test_indicadores_medios_por_ccaa_promedian_sus_municipios(
    con: duckdb.DuckDBPyConnection,
) -> None:
    # Act
    medias = indicadores_medios_por_ccaa(con, ["pct_renovable"])
    por_ccaa = medias.set_index("cod_ccaa_ine")

    # Assert: Madrid (30 y 50), Cataluña (10 y 20), Canarias (70)
    assert por_ccaa.loc["13", "pct_renovable"] == pytest.approx(40.0)
    assert por_ccaa.loc["09", "pct_renovable"] == pytest.approx(15.0)
    assert por_ccaa.loc["05", "pct_renovable"] == pytest.approx(70.0)
    assert por_ccaa.loc["13", "municipios"] == 2
    assert por_ccaa.loc["13", "ccaa"] == "Comunidad de Madrid"


def test_precio_medio_anual_por_tipo(con: duckdb.DuckDBPyConnection) -> None:
    # Act
    precios = precio_medio_anual(con)

    # Assert: PVPC 2024 = 100; PVPC 2025 = (60 + 80) / 2; spot 2025 = (40 + 60) / 2
    precio = {(f.anio, f.tipo_precio): f.precio_medio_eur_mwh for f in precios.itertuples()}
    assert precio[(2024, "PVPC")] == pytest.approx(100.0)
    assert precio[(2025, "PVPC")] == pytest.approx(70.0)
    assert precio[(2025, "Precio mercado spot")] == pytest.approx(50.0)
    assert precios.set_index(["anio", "tipo_precio"]).loc[(2025, "PVPC"), "dias"] == 2


def test_precio_medio_anual_filtra_por_tipo(con: duckdb.DuckDBPyConnection) -> None:
    # Act
    precios = precio_medio_anual(con, tipo_precio="PVPC")

    # Assert
    assert set(precios["tipo_precio"]) == {"PVPC"}
    assert list(precios["anio"]) == [2024, 2025]


def test_municipios_con_cpd_con_sus_indicadores(con: duckdb.DuckDBPyConnection) -> None:
    # Act
    con_cpd = municipios_con_cpd(con, ["pct_renovable", "poblacion_50km"])

    # Assert: solo Madrid (2 CPD) y Barcelona (1 CPD); Alcobendas y Sabadell no tienen
    assert list(con_cpd["cod_ine"]) == ["28001", "08001"]
    assert list(con_cpd["n_cpd"]) == [2, 1]
    assert list(con_cpd.columns) == [
        "cod_ine",
        "nombre",
        "provincia",
        "n_cpd",
        "pct_renovable",
        "poblacion_50km",
    ]
    assert con_cpd.iloc[0]["pct_renovable"] == pytest.approx(30.0)


def test_municipios_con_cpd_sin_indicadores_devuelve_todos(
    con: duckdb.DuckDBPyConnection,
) -> None:
    # Act
    con_cpd = municipios_con_cpd(con)

    # Assert: los 4 atributos de identificación más el número de CPD y los indicadores
    assert len(con_cpd.columns) == 4 + len(indicadores_disponibles(con))


def test_abrir_almacen_falla_si_la_base_no_existe(tmp_path: Path) -> None:
    # Act / Assert
    with pytest.raises(FileNotFoundError, match="build"):
        abrir_almacen(tmp_path / "no_existe.duckdb")
