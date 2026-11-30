"""Tests de los contornos municipales y el GeoJSON del mapa (sin red, con datos sintéticos)."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Polygon, box

from cpd import config
from cpd.etl import geometrias

LADO = 0.1  # grados


def _lau(tmp_path: Path) -> Path:
    """GeoJSON con la forma de GISCO LAU: 3 municipios de ES, uno repetido, uno de PT y uno vacío."""
    filas = [
        ("ES", "ES_1001", box(-3.0, 40.0, -3.0 + LADO, 40.0 + LADO)),
        ("ES", "ES_28079", box(-3.0 + LADO, 40.0, -3.0 + 2 * LADO, 40.0 + LADO)),
        ("ES", "ES_08019", box(2.0, 41.0, 2.0 + LADO, 41.0 + LADO)),
        ("ES", "ES_08019", box(5.0, 41.0, 5.0 + LADO, 41.0 + LADO)),  # repetido
        ("PT", "PT_1001", box(-8.0, 38.0, -7.9, 38.1)),
    ]
    tabla = gpd.GeoDataFrame(
        {
            "CNTR_CODE": [f[0] for f in filas],
            "GISCO_ID": [f[1] for f in filas],
        },
        geometry=[f[2] for f in filas],
        crs="EPSG:4326",
    )
    ruta = tmp_path / geometrias.NOMBRE_LAU
    tabla.to_file(ruta, driver="GeoJSON")
    return ruta


def test_leer_contornos_filtra_pais_rellena_ceros_y_quita_repetidos(tmp_path):
    contornos = geometrias.leer_contornos(_lau(tmp_path))

    assert contornos["codigo_ine"].tolist() == ["01001", "08019", "28079"]
    assert list(contornos.columns) == ["codigo_ine", "geometry"]
    assert contornos.crs.to_epsg() == 4326
    # Se conserva la primera aparición del código repetido (la de longitud 2.0).
    assert contornos.set_index("codigo_ine").loc["08019"].geometry.bounds[0] == pytest.approx(2.0)


def test_leer_contornos_limita_a_los_codigos_pedidos(tmp_path):
    contornos = geometrias.leer_contornos(_lau(tmp_path), pd.Series(["28079", "99999"]))

    assert contornos["codigo_ine"].tolist() == ["28079"]


def test_reparar_geometrias_deja_todo_valido():
    lazo = Polygon([(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)])  # corbata: inválido
    contornos = gpd.GeoDataFrame({"codigo_ine": ["00001"]}, geometry=[lazo], crs="EPSG:4326")

    reparado = geometrias.reparar_geometrias(contornos)

    assert not contornos.geometry.is_valid.all()
    assert reparado.geometry.is_valid.all()


def test_simplificar_quita_vertices_menores_que_la_tolerancia_y_mantiene_vecinos_pegados():
    # Dos vecinos que comparten una frontera con una muesca de ~50 m (0,0005° ≈ 55 m de ancho).
    muesca = 0.0005
    izquierda = Polygon(
        [(0, 0), (0.1, 0), (0.1, 0.05), (0.1 + muesca, 0.06), (0.1, 0.07), (0.1, 0.1), (0, 0.1)]
    )
    derecha = Polygon(
        [(0.1, 0), (0.2, 0), (0.2, 0.1), (0.1, 0.1), (0.1, 0.07), (0.1 + muesca, 0.06), (0.1, 0.05)]
    )
    contornos = gpd.GeoDataFrame(
        {"codigo_ine": ["00001", "00002"]}, geometry=[izquierda, derecha], crs="EPSG:4326"
    )

    simples = geometrias.simplificar(contornos, tolerancia_m=300)

    assert len(simples.geometry.iloc[0].exterior.coords) < len(izquierda.exterior.coords)
    assert simples.crs == contornos.crs
    # La frontera simplificada es la misma para los dos: no se abre ningún hueco.
    union = simples.geometry.union_all()
    assert union.is_valid
    assert simples.geometry.iloc[0].intersection(simples.geometry.iloc[1]).length > 0.09


def test_construir_mapa_une_nombres_y_usa_el_codigo_si_falta():
    contornos = gpd.GeoDataFrame(
        {"codigo_ine": ["01001", "28079"]},
        geometry=[box(0, 40, 0.1, 40.1), box(0.1, 40, 0.2, 40.1)],
        crs="EPSG:4326",
    )
    nombres = pd.DataFrame({"codigo_ine": ["28079"], "nombre": ["Madrid"]})

    mapa = geometrias.construir_mapa(contornos, nombres)

    assert list(mapa.columns) == ["codigo_ine", "nombre", "geometry"]
    assert mapa["nombre"].tolist() == ["01001", "Madrid"]


def test_escribir_geojson_redondea_a_los_decimales_pedidos(tmp_path):
    mapa = gpd.GeoDataFrame(
        {"codigo_ine": ["01001"], "nombre": ["Alfa"]},
        geometry=[box(-3.123456789, 40.123456789, -3.0, 40.2)],
        crs="EPSG:4326",
    )

    destino = geometrias.escribir_geojson(mapa, tmp_path / "mapa.geojson", decimales=3)

    datos = json.loads(destino.read_text(encoding="utf-8"))
    propiedades = datos["features"][0]["properties"]
    assert propiedades == {"codigo_ine": "01001", "nombre": "Alfa"}
    coordenadas = {
        c for anillo in datos["features"][0]["geometry"]["coordinates"] for c in map(tuple, anillo)
    }
    assert (-3.123, 40.123) in coordenadas
    assert not (tmp_path / "mapa.geojson.part").exists()


def test_ejecutar_escribe_el_mapa_con_los_municipios_de_la_tabla_base(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(config, "WAREHOUSE_DIR", tmp_path / "wh")
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path / "models")
    monkeypatch.setattr(config, "FIGURES_DIR", tmp_path / "fig")
    (tmp_path / "raw" / "gisco").mkdir(parents=True)
    _lau(tmp_path / "raw" / "gisco")
    (tmp_path / "processed").mkdir()
    pd.DataFrame(
        {"codigo_ine": ["01001", "08019", "28079"], "nombre": ["Alfa", "Beta", "Gamma"]}
    ).to_parquet(tmp_path / "processed" / "municipios.parquet")

    resumen = geometrias.ejecutar()

    assert resumen.municipios == 3
    assert resumen.geometrias_invalidas == 0
    assert resumen.correcto
    datos = json.loads((tmp_path / "processed" / "mapa_municipios.geojson").read_text("utf-8"))
    assert {f["properties"]["codigo_ine"] for f in datos["features"]} == {"01001", "08019", "28079"}


def test_ejecutar_falla_si_gisco_no_tiene_algun_municipio(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    for nombre in ("WAREHOUSE_DIR", "MODELS_DIR", "FIGURES_DIR"):
        monkeypatch.setattr(config, nombre, tmp_path / nombre)
    (tmp_path / "raw" / "gisco").mkdir(parents=True)
    _lau(tmp_path / "raw" / "gisco")
    (tmp_path / "processed").mkdir()
    pd.DataFrame({"codigo_ine": ["01001", "99999"], "nombre": ["A", "B"]}).to_parquet(
        tmp_path / "processed" / "municipios.parquet"
    )

    with pytest.raises(ValueError, match="Faltan contornos"):
        geometrias.ejecutar()
