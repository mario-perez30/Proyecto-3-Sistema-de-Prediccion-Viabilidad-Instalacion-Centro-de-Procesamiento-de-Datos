"""Tests de la asignación de CPD a municipios y de la variable objetivo."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from cpd.validacion.objetivo import (
    METODO_CENTROIDE,
    METODO_CONTORNO,
    SIN_ASIGNAR,
    anadir_objetivo,
    asignar_cpd,
    cargar_contornos,
    resumen_asignacion,
)


@pytest.fixture
def municipios() -> pd.DataFrame:
    """Tres municipios: A y B contiguos (A es grande y su centroide queda lejos de su casco)."""
    return pd.DataFrame(
        {
            "codigo_ine": ["00001", "00002", "00003"],
            "lat": [40.0, 40.0, 38.0],
            "lon": [-3.5, -3.0, -4.0],
        }
    )


@pytest.fixture
def contornos() -> gpd.GeoDataFrame:
    """A = [-4.6, -3.4] x [39.5, 40.5]; B = [-3.4, -2.9] x [39.5, 40.5]; C lejos."""
    return gpd.GeoDataFrame(
        {"codigo_ine": ["00001", "00002", "00003"]},
        geometry=[
            box(-4.6, 39.5, -3.4, 40.5),
            box(-3.4, 39.5, -2.9, 40.5),
            box(-4.5, 37.5, -3.5, 38.5),
        ],
        crs="EPSG:4326",
    )


def _cpd(lat: float, lon: float) -> pd.DataFrame:
    return pd.DataFrame({"nombre": ["x"], "ciudad": ["y"], "lat": [lat], "lon": [lon]})


def test_point_inside_a_polygon_goes_to_that_municipality_even_if_its_centroid_is_farther(
    municipios, contornos
):
    # El punto está dentro de B pero a 0,11º del centroide de A y a 0,39º del de B: manda el contorno.
    existentes = _cpd(40.0, -3.39)

    asignacion = asignar_cpd(existentes, municipios, contornos)

    assert asignacion.loc[0, "codigo_ine"] == "00002"
    assert asignacion.loc[0, "metodo_asignacion"] == METODO_CONTORNO


def test_point_outside_every_polygon_goes_to_nearest_centroid_within_radius(municipios, contornos):
    existentes = _cpd(40.0, -2.85)  # fuera de B por 0,05º (~4 km), a ~11 km del centroide de B

    asignacion = asignar_cpd(existentes, municipios, contornos, radio_km=15)

    assert asignacion.loc[0, "codigo_ine"] == "00002"
    assert asignacion.loc[0, "metodo_asignacion"] == METODO_CENTROIDE


def test_point_beyond_the_radius_is_left_unassigned(municipios, contornos):
    existentes = _cpd(43.0, -4.0)  # a más de 300 km de cualquier centroide

    asignacion = asignar_cpd(existentes, municipios, contornos, radio_km=10)

    assert pd.isna(asignacion.loc[0, "codigo_ine"])
    assert asignacion.loc[0, "metodo_asignacion"] == SIN_ASIGNAR


def test_without_contours_only_the_centroid_criterion_applies(municipios):
    existentes = _cpd(40.01, -3.01)

    asignacion = asignar_cpd(existentes, municipios, contornos=None)

    assert asignacion.loc[0, "codigo_ine"] == "00002"
    assert asignacion.loc[0, "metodo_asignacion"] == METODO_CENTROIDE


def test_point_on_the_border_of_two_polygons_is_counted_once(municipios, contornos):
    existentes = _cpd(40.0, -3.4)  # justo en la frontera entre A y B

    asignacion = asignar_cpd(existentes, municipios, contornos)

    assert len(asignacion) == 1
    assert asignacion.loc[0, "codigo_ine"] in {"00001", "00002"}


def test_cpd_without_coordinates_are_dropped_instead_of_failing(municipios, contornos):
    existentes = pd.concat([_cpd(40.0, -3.0), _cpd(float("nan"), float("nan"))])

    asignacion = asignar_cpd(existentes, municipios, contornos)

    assert len(asignacion) == 1


def test_empty_cpd_table_returns_empty_assignment(municipios, contornos):
    vacio = pd.DataFrame({"nombre": [], "ciudad": [], "lat": [], "lon": []})

    asignacion = asignar_cpd(vacio, municipios, contornos)

    assert asignacion.empty
    assert "metodo_asignacion" in asignacion.columns


def test_anadir_objetivo_counts_cpd_and_flags_municipalities(tabla_base, existentes):
    asignacion = asignar_cpd(existentes, tabla_base)

    con_objetivo = anadir_objetivo(tabla_base, asignacion)

    assert con_objetivo["n_cpd_existentes"].sum() == len(existentes)
    assert con_objetivo["hay_cpd"].sum() == existentes["nombre"].nunique()
    assert "hay_cpd" not in tabla_base.columns  # no muta la entrada


def test_two_cpd_in_the_same_municipality_count_twice_but_flag_once(tabla_base, existentes):
    duplicados = pd.concat([existentes, existentes.iloc[[0]]], ignore_index=True)
    asignacion = asignar_cpd(duplicados, tabla_base)

    con_objetivo = anadir_objetivo(tabla_base, asignacion)

    assert con_objetivo["n_cpd_existentes"].max() == 2
    assert con_objetivo["hay_cpd"].sum() == len(existentes)


def test_raises_when_there_are_too_few_positive_municipalities(tabla_base, existentes):
    asignacion = asignar_cpd(existentes.iloc[:2], tabla_base)

    with pytest.raises(ValueError, match="Solo 2 municipios"):
        anadir_objetivo(tabla_base, asignacion)


def test_resumen_asignacion_splits_by_criterion(municipios, contornos):
    existentes = pd.concat([_cpd(40.0, -4.0), _cpd(40.0, -2.85), _cpd(43.0, -4.0)])

    resumen = resumen_asignacion(asignar_cpd(existentes, municipios, contornos, radio_km=15))

    assert resumen == {
        "cpd": 3,
        "por_contorno": 1,
        "por_centroide": 1,
        "sin_asignar": 1,
        "municipios_con_cpd": 2,
    }


def test_cargar_contornos_filters_spain_and_builds_the_ine_code(tmp_path, contornos):
    propiedades = pd.DataFrame(
        {
            "CNTR_CODE": ["ES", "ES", "FR"],
            "LAU_ID": ["1", None, "75056"],
            "GISCO_ID": ["ES_00001", "ES_28079", "FR_75056"],
        }
    )
    francia = gpd.GeoDataFrame(
        propiedades, geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1), box(5, 45, 6, 46)], crs="EPSG:4326"
    )
    ruta = tmp_path / "lau.geojson"
    francia.to_file(ruta, driver="GeoJSON")

    resultado = cargar_contornos(ruta)

    assert sorted(resultado["codigo_ine"]) == ["00001", "28079"]


def test_cargar_contornos_returns_none_when_the_file_is_missing(tmp_path):
    assert cargar_contornos(tmp_path / "no_existe.geojson") is None
