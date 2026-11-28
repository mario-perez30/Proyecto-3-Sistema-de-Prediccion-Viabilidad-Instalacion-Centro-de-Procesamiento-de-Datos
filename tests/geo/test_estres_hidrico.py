"""Tests de la asignación de estrés hídrico (Aqueduct) con subcuencas sintéticas."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

from p3_planificacion_cpd.geo import agua

CRS_METRICO = "EPSG:3035"
CFG = {"pais_iso3": "ESP", "valor_nulo": -9999, "campo_futuro": "bau50_ws_x_s"}


def _subcuencas() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "gid_0": ["ESP", "ESP", "ESP", "PRT"],
            "pfaf_id": [1, -9999, 3, 4],
            "bws_score": [2.0, -9999.0, 4.5, 1.0],
            "bws_cat": [1.0, -9999.0, 3.0, 0.0],
            "bws_label": ["Low - Medium", None, "High", "Low"],
        },
        geometry=[box(-4, 40, -3, 41), box(-3, 40, -2, 41), box(-2, 40, -1, 41), box(0, 40, 1, 41)],
        crs="EPSG:4326",
    )


def _futuro() -> pd.DataFrame:
    return pd.DataFrame({"pfaf_id": [1.0, 3.0], "bau50_ws_x_s": [2.5, 4.9]})


def _puntos() -> gpd.GeoSeries:
    return gpd.GeoSeries(
        [Point(-3.5, 40.5), Point(-2.1, 40.5), Point(-2.9, 40.5), Point(-3.5, 42.5)],
        index=["a", "nula_cerca_de_c", "nula_cerca_de_a", "fuera"],
        crs="EPSG:4326",
    )


def test_punto_en_subcuenca_valida_toma_su_valor_sin_imputar():
    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), _futuro(), CFG, CRS_METRICO)

    fila = tabla.set_index("cod_ine").loc["a"]
    assert fila["estres_hidrico_score"] == 2.0
    assert fila["estres_hidrico_cat"] == 1
    assert not fila["estres_hidrico_imputado"]
    assert fila["estres_hidrico_2050"] == 2.5


def test_punto_en_subcuenca_nula_usa_la_valida_mas_cercana_y_se_marca():
    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), _futuro(), CFG, CRS_METRICO)

    por_cod = tabla.set_index("cod_ine")
    assert por_cod.loc["nula_cerca_de_c", "estres_hidrico_score"] == 4.5
    assert por_cod.loc["nula_cerca_de_a", "estres_hidrico_score"] == 2.0
    assert por_cod.loc["nula_cerca_de_c", "estres_hidrico_imputado"]
    assert por_cod.loc["nula_cerca_de_a", "estres_hidrico_2050"] == 2.5


def test_punto_fuera_de_toda_subcuenca_se_imputa_y_ignora_otros_paises():
    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), _futuro(), CFG, CRS_METRICO)

    fila = tabla.set_index("cod_ine").loc["fuera"]
    assert fila["estres_hidrico_imputado"]
    assert fila["estres_hidrico_score"] in (2.0, 4.5)  # nunca la subcuenca portuguesa


def test_futuro_con_valor_nulo_da_nan():
    futuro = pd.DataFrame({"pfaf_id": [1.0, 3.0], "bau50_ws_x_s": [-9999.0, 4.9]})

    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), futuro, CFG, CRS_METRICO)

    assert pd.isna(tabla.set_index("cod_ine").loc["a", "estres_hidrico_2050"])


@pytest.mark.parametrize("orden", [[0, 1, 2, 3], [3, 2, 1, 0]])
def test_resultado_no_depende_del_orden_de_los_puntos(orden):
    puntos = _puntos().iloc[orden]

    tabla = agua.calcular_estres_hidrico(puntos, _subcuencas(), _futuro(), CFG, CRS_METRICO)

    assert tabla.set_index("cod_ine").loc["a", "estres_hidrico_score"] == 2.0
    assert len(tabla) == 4
