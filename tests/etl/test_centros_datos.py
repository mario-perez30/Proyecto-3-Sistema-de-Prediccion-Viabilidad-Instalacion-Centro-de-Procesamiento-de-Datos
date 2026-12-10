"""Tests de la unión de CPD existentes (PeeringDB + OpenStreetMap), sin red."""

from __future__ import annotations

import json

import pandas as pd

from cpd.etl import centros_datos


def _osm(tmp_path):
    datos = {
        "elements": [
            {"type": "node", "lat": 40.4000, "lon": -3.7000, "tags": {"name": "Mismo CPD"}},
            {
                "type": "way",
                "center": {"lat": 41.3900, "lon": 2.1600},
                "tags": {"name": "CPD nuevo", "operator": "Operador"},
            },
            {"type": "way", "tags": {"name": "Sin coordenadas"}},
        ]
    }
    ruta = tmp_path / "cpd_ES.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return ruta


def test_leer_osm_usa_el_centro_de_las_vias_y_descarta_sin_coordenadas(tmp_path):
    tabla = centros_datos.leer_osm(_osm(tmp_path))

    assert list(tabla.columns) == centros_datos.COLUMNAS
    assert tabla["nombre"].tolist() == ["Mismo CPD", "CPD nuevo"]
    assert tabla.loc[1, "operador"] == "Operador"
    assert (tabla["fuente"] == "osm").all()


def test_combinar_descarta_los_de_osm_que_ya_estan_en_peeringdb(tmp_path):
    peeringdb = pd.DataFrame(
        {
            "nombre": ["Interxion", "Sin coordenadas"],
            "ciudad": ["Madrid", "?"],
            "lat": [40.4010, None],  # a ~110 m del primero de OSM
            "lon": [-3.7000, None],
        }
    )

    tabla = centros_datos.combinar(peeringdb, centros_datos.leer_osm(_osm(tmp_path)))

    assert tabla["nombre"].tolist() == ["Interxion", "CPD nuevo"]
    assert tabla["fuente"].tolist() == ["peeringdb", "osm"]


def test_sin_osm_se_quedan_los_de_peeringdb():
    peeringdb = pd.DataFrame({"nombre": ["A"], "lat": [40.0], "lon": [-3.0]})
    osm = pd.DataFrame(columns=centros_datos.COLUMNAS)

    assert len(centros_datos.combinar(peeringdb, osm)) == 1


def test_cargar_sin_tabla_procesada_usa_peeringdb(tmp_path, monkeypatch):
    from cpd import viabilidad

    esperado = pd.DataFrame({"nombre": ["A"], "lat": [40.0], "lon": [-3.0]})
    monkeypatch.setattr(viabilidad, "cpd_existentes", lambda: esperado)

    assert centros_datos.cargar(tmp_path / "no_existe.parquet") is esperado
