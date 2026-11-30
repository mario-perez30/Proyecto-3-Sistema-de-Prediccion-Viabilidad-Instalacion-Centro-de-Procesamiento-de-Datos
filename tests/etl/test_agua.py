"""Tests del estrés hídrico: asignación de subcuenca (Aqueduct sintético), parquet y descarga."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
import responses
from shapely.geometry import Point, box

from cpd import config
from cpd.etl import agua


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
    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), _futuro())

    fila = tabla.set_index("codigo_ine").loc["a"]
    assert fila["estres_hidrico_score"] == 2.0
    assert fila["estres_hidrico_cat"] == 1
    assert not fila["estres_hidrico_imputado"]
    assert fila["estres_hidrico_2050"] == 2.5


def test_punto_en_subcuenca_nula_usa_la_valida_mas_cercana_y_se_marca():
    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), _futuro())

    por_cod = tabla.set_index("codigo_ine")
    assert por_cod.loc["nula_cerca_de_c", "estres_hidrico_score"] == 4.5
    assert por_cod.loc["nula_cerca_de_a", "estres_hidrico_score"] == 2.0
    assert por_cod.loc["nula_cerca_de_c", "estres_hidrico_imputado"]
    assert por_cod.loc["nula_cerca_de_a", "estres_hidrico_2050"] == 2.5


def test_punto_fuera_de_toda_subcuenca_se_imputa_y_ignora_otros_paises():
    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), _futuro())

    fila = tabla.set_index("codigo_ine").loc["fuera"]
    assert fila["estres_hidrico_imputado"]
    assert fila["estres_hidrico_score"] in (2.0, 4.5)  # nunca la subcuenca portuguesa


def test_futuro_con_valor_nulo_da_nan():
    futuro = pd.DataFrame({"pfaf_id": [1.0, 3.0], "bau50_ws_x_s": [-9999.0, 4.9]})

    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), futuro)

    assert pd.isna(tabla.set_index("codigo_ine").loc["a", "estres_hidrico_2050"])


@pytest.mark.parametrize("orden", [[0, 1, 2, 3], [3, 2, 1, 0]])
def test_resultado_no_depende_del_orden_de_los_puntos(orden):
    puntos = _puntos().iloc[orden]

    tabla = agua.calcular_estres_hidrico(puntos, _subcuencas(), _futuro())

    assert tabla.set_index("codigo_ine").loc["a", "estres_hidrico_score"] == 2.0
    assert len(tabla) == 4


def test_resultado_tiene_las_columnas_del_contrato_y_categoria_entera():
    tabla = agua.calcular_estres_hidrico(_puntos(), _subcuencas(), _futuro())

    assert list(tabla.columns) == [
        "codigo_ine",
        "estres_hidrico_score",
        "estres_hidrico_2050",
        "estres_hidrico_cat",
        "estres_hidrico_imputado",
    ]
    assert str(tabla["estres_hidrico_cat"].dtype) == "Int64"


def test_ruta_gdb_apunta_dentro_del_zip_sin_descomprimir(tmp_path):
    ruta = agua.ruta_gdb(tmp_path / "aq.zip")

    assert ruta.startswith("/vsizip/")
    assert ruta.endswith(agua.GDB_INTERNO)


@responses.activate
def test_descargar_baja_el_zip_una_vez_y_escribe_meta(tmp_path):
    destino = tmp_path / "agua" / agua.NOMBRE_ZIP
    responses.get(agua.URL_AQUEDUCT, body=b"PK zip simulado")

    agua.descargar(destino)
    agua.descargar(destino)

    assert destino.read_bytes() == b"PK zip simulado"
    assert (destino.parent / "_meta.json").is_file()
    assert len(responses.calls) == 1


def test_ejecutar_usa_lat_lon_de_municipios_y_escribe_una_fila_por_municipio(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    (tmp_path / "raw" / "agua").mkdir(parents=True)
    (tmp_path / "raw" / "agua" / agua.NOMBRE_ZIP).write_bytes(b"zip")
    (tmp_path / "processed").mkdir()
    pd.DataFrame(
        {
            "codigo_ine": ["00001", "00002", "00003"],
            "lat": [40.5, 40.5, 40.5],
            "lon": [-3.5, -2.1, -1.5],  # subcuenca válida, nula (imputada) y válida
        }
    ).to_parquet(tmp_path / "processed" / "municipios.parquet")
    monkeypatch.setattr(agua, "leer_subcuencas", lambda gdb, bbox: _subcuencas())
    monkeypatch.setattr(agua, "leer_atributos_futuros", lambda gdb, bbox: _futuro())

    resumen = agua.ejecutar()

    tabla = pd.read_parquet(tmp_path / "processed" / "agua_municipios.parquet")
    assert tabla["codigo_ine"].tolist() == ["00001", "00002", "00003"]
    assert tabla["estres_hidrico_score"].tolist() == [2.0, 4.5, 4.5]
    assert tabla["estres_hidrico_imputado"].tolist() == [False, True, False]
    assert resumen.municipios == 3
    assert resumen.imputados == 1
    assert resumen.correcto
