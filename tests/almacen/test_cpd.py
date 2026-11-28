"""Asignación de CPD existentes a municipios por punto en polígono."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

from p3_planificacion_cpd.almacen.cargar import Fuentes
from p3_planificacion_cpd.almacen.cpd import (
    COLUMNA_CUENTA,
    asignar_cod_ine,
    leer_municipios_geo,
    verificar_contra_silver,
)


def _cod_por_id(asignadas: pd.DataFrame) -> dict[int, str | None]:
    """Mapa id de instalación -> cod_ine (None si no tiene municipio)."""
    return {int(fila.id): fila.cod_ine for fila in asignadas.itertuples()}


def _municipios_en_memoria(cajas: list[tuple[str, BaseGeometry]]) -> gpd.GeoDataFrame:
    """GeoDataFrame de municipios (cod_ine y polígono WGS84) construido en memoria."""
    return gpd.GeoDataFrame(
        {"cod_ine": [cod for cod, _ in cajas]},
        geometry=[caja for _, caja in cajas],
        crs="EPSG:4326",
    )


def _silver_recuento(fuentes: Fuentes) -> pd.DataFrame:
    """Columnas ``cod_ine`` y ``n_cpd_existentes`` de la tabla silver de indicadores."""
    return pd.read_parquet(fuentes.indicadores, columns=["cod_ine", COLUMNA_CUENTA])


def test_asigna_cada_instalacion_al_municipio_que_la_contiene(
    fuentes_sinteticas: Fuentes,
) -> None:
    # Arrange
    instalaciones = pd.read_parquet(fuentes_sinteticas.facilities)
    municipios = leer_municipios_geo(fuentes_sinteticas.municipios_geo)

    # Act
    asignadas = _cod_por_id(asignar_cod_ine(instalaciones, municipios))

    # Assert: sin coordenadas (4) y en el mar (5) no hay municipio
    assert asignadas == {1: "28001", 2: "28001", 3: "08001", 4: None, 5: None}


def test_conserva_las_filas_y_el_orden_de_las_instalaciones(fuentes_sinteticas: Fuentes) -> None:
    # Arrange
    instalaciones = pd.read_parquet(fuentes_sinteticas.facilities)
    municipios = leer_municipios_geo(fuentes_sinteticas.municipios_geo)

    # Act
    asignadas = asignar_cod_ine(instalaciones, municipios)

    # Assert
    assert list(asignadas["id"]) == list(instalaciones["id"])


def test_en_el_limite_entre_dos_municipios_gana_el_primero() -> None:
    # Arrange: dos municipios que comparten el meridiano -3,6; la instalación cae justo en él
    municipios = _municipios_en_memoria(
        [("28001", box(-3.8, 40.3, -3.6, 40.5)), ("28002", box(-3.6, 40.3, -3.4, 40.5))]
    )
    instalaciones = pd.DataFrame({"id": [1], "lon": [-3.6], "lat": [40.4]})

    # Act
    asignadas = asignar_cod_ine(instalaciones, municipios)

    # Assert
    assert asignadas["cod_ine"].iloc[0] == "28001"


def test_verifica_el_recuento_contra_silver(fuentes_sinteticas: Fuentes) -> None:
    # Arrange
    instalaciones = pd.read_parquet(fuentes_sinteticas.facilities)
    asignadas = asignar_cod_ine(
        instalaciones, leer_municipios_geo(fuentes_sinteticas.municipios_geo)
    )

    # Act / Assert: no lanza cuando los recuentos coinciden
    verificar_contra_silver(asignadas, _silver_recuento(fuentes_sinteticas))


def test_rechaza_un_recuento_que_no_coincide_con_silver(fuentes_sinteticas: Fuentes) -> None:
    # Arrange: silver dice que 08002 tiene un CPD y el cruce no lo encuentra
    instalaciones = pd.read_parquet(fuentes_sinteticas.facilities)
    asignadas = asignar_cod_ine(
        instalaciones, leer_municipios_geo(fuentes_sinteticas.municipios_geo)
    )
    silver = _silver_recuento(fuentes_sinteticas)
    silver.loc[silver["cod_ine"] == "08002", COLUMNA_CUENTA] = 1

    # Act / Assert
    with pytest.raises(ValueError, match="08002"):
        verificar_contra_silver(asignadas, silver)
