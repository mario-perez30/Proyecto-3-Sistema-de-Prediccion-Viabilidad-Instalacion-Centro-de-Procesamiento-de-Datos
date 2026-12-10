import json

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import requests
import responses
from shapely.geometry import box

from cpd.etl import infraestructura


def test_voltaje_maximo_toma_el_mayor_y_entiende_kv():
    textos = pd.Series(["400000;220000", "132_kv", "66000", "alto", None])

    voltaje = infraestructura.voltaje_maximo_v(textos)

    assert voltaje.iloc[0] == 400_000
    assert voltaje.iloc[1] == 132_000
    assert voltaje.iloc[2] == 66_000
    assert voltaje.iloc[3:].isna().all()


def test_excluir_puertos_recreativos_conserva_los_sin_nombre():
    puertos = pd.DataFrame(
        {
            "name": [
                "Puerto de Valencia",
                "Club Náutico de Vigo",
                "Marina Salou",
                "Port Esportiu",
                None,
            ]
        }
    )

    sin_recreo = infraestructura.excluir_puertos_recreativos(puertos)

    assert sin_recreo["name"].tolist()[:1] == ["Puerto de Valencia"]
    assert len(sin_recreo) == 3  # Valencia, «Port Esportiu» (no coincide) y el sin nombre


def test_centro_usa_nodo_center_o_bounds():
    assert infraestructura._centro({"lat": 1.0, "lon": 2.0}) == (1.0, 2.0)
    assert infraestructura._centro({"center": {"lat": 3.0, "lon": 4.0}}) == (3.0, 4.0)
    limites = {"minlat": 0.0, "maxlat": 2.0, "minlon": 10.0, "maxlon": 12.0}
    assert infraestructura._centro({"bounds": limites}) == (1.0, 11.0)


def test_geometria_osm_way_y_relacion_con_hueco():
    cuadrado = [(0, 0), (0, 4), (4, 4), (4, 0), (0, 0)]
    hueco = [(1, 1), (1, 2), (2, 2), (2, 1), (1, 1)]

    def puntos(coords):
        return [{"lat": y, "lon": x} for x, y in coords]

    vía = {"type": "way", "id": 1, "geometry": puntos(cuadrado)}
    relacion = {
        "type": "relation",
        "id": 2,
        "members": [
            {"type": "way", "role": "outer", "geometry": puntos(cuadrado)},
            {"type": "way", "role": "inner", "geometry": puntos(hueco)},
        ],
    }

    assert infraestructura.geometria_osm(vía).area == pytest.approx(16)
    assert infraestructura.geometria_osm(relacion).area == pytest.approx(15)
    assert infraestructura.geometria_osm({"type": "way", "geometry": puntos(cuadrado[:2])}) is None


def test_leer_suelo_industrial_no_duplica_objetos_de_zonas_vecinas(tmp_path):
    vertices = [
        {"lat": 0, "lon": 0},
        {"lat": 0, "lon": 1},
        {"lat": 1, "lon": 1},
        {"lat": 0, "lon": 0},
    ]
    contenido = {"elements": [{"type": "way", "id": 7, "geometry": vertices}]}
    for nombre in ("a.json", "b.json"):
        (tmp_path / nombre).write_text(json.dumps(contenido))

    suelo = infraestructura.leer_suelo_industrial([tmp_path / "a.json", tmp_path / "b.json"])

    assert len(suelo) == 1


def test_porcentaje_suelo_industrial_une_solapes_y_recorta_al_municipio():
    municipios = gpd.GeoSeries([box(0, 0, 10, 10), box(20, 0, 30, 10)])
    industrial = gpd.GeoSeries([box(0, 0, 5, 10), box(0, 0, 5, 10), box(8, 0, 14, 10)])

    porcentaje = infraestructura.porcentaje_suelo_industrial(municipios, industrial)

    assert porcentaje[0] == pytest.approx(70.0)  # 50 % (duplicado una vez) + 20 % recortado
    assert porcentaje[1] == 0.0


def test_distancias_usan_los_umbrales_de_voltaje_y_excluyen_puertos_recreativos():
    municipios = pd.DataFrame({"codigo_ine": ["a"], "lat": [40.0], "lon": [-3.0]})
    subestaciones = pd.DataFrame(
        {
            "lat": [40.0, 40.5, 41.0],
            "lon": [-3.0, -3.0, -3.0],
            "voltage": ["132000", "220000", "400000"],
        }
    )
    puertos = pd.DataFrame(
        {"lat": [40.0, 42.0], "lon": [-3.0, -3.0], "name": ["Club Náutico", "Puerto"]}
    )

    tabla = infraestructura.distancias_infraestructura(municipios, subestaciones, puertos)

    assert tabla.loc[0, "dist_subestacion_220kv_km"] == pytest.approx(55.6, abs=1)
    assert tabla.loc[0, "dist_subestacion_400kv_km"] == pytest.approx(111.2, abs=1)
    assert tabla.loc[0, "dist_puerto_km"] == pytest.approx(222.4, abs=1)


def test_distancia_es_nan_si_no_hay_destinos():
    municipios = pd.DataFrame({"codigo_ine": ["a"], "lat": [40.0], "lon": [-3.0]})
    subestaciones = pd.DataFrame({"lat": [40.0], "lon": [-3.0], "voltage": ["10000"]})
    puertos = pd.DataFrame({"lat": [40.0], "lon": [-3.0], "name": ["Puerto"]})

    tabla = infraestructura.distancias_infraestructura(municipios, subestaciones, puertos)

    assert np.isnan(tabla.loc[0, "dist_subestacion_220kv_km"])


def test_calcular_devuelve_las_columnas_del_contrato():
    municipios = pd.DataFrame({"codigo_ine": ["a", "b"], "lat": [40.0, 41.0], "lon": [-3.0, -3.0]})
    subestaciones = pd.DataFrame({"lat": [40.0], "lon": [-3.0], "voltage": ["400000"]})
    puertos = pd.DataFrame({"lat": [40.0], "lon": [-3.0], "name": ["Puerto"]})

    tabla = infraestructura.calcular(municipios, subestaciones, puertos, pd.Series({"a": 12.5}))

    assert list(tabla.columns) == infraestructura.COLUMNAS_SALIDA
    assert tabla["pct_suelo_industrial"].iloc[0] == 12.5
    assert np.isnan(tabla["pct_suelo_industrial"].iloc[1])


def test_leer_contornos_usa_los_de_geometrias(monkeypatch):
    # El GISCO real no trae LAU_ID: los contornos salen de cpd.etl.geometrias.
    esperado = gpd.GeoDataFrame({"codigo_ine": ["28079"]}, geometry=[box(0, 0, 1, 1)])
    monkeypatch.setattr("cpd.etl.geometrias.leer_contornos_municipios", lambda: esperado)

    assert infraestructura.leer_contornos() is esperado


@pytest.fixture
def sin_esperas(tmp_path, monkeypatch):
    monkeypatch.setattr(infraestructura.config, "RAW_DIR", tmp_path)
    monkeypatch.setattr(infraestructura.time, "sleep", lambda _s: None)
    return tmp_path


@responses.activate
def test_descargar_cambia_de_servidor_y_no_repite_lo_descargado(sin_esperas):
    primero, segundo = infraestructura.ENDPOINTS_OVERPASS
    responses.post(primero, status=504)
    responses.post(segundo, json={"elements": []})

    carpeta = infraestructura.descargar()
    llamadas = len(responses.calls)
    infraestructura.descargar()

    assert (carpeta / "subestaciones_ES.json").exists()
    assert (carpeta / "puertos_ES.json").exists()
    assert (carpeta / "suelo_industrial_ES.json").exists()
    assert (carpeta / "_meta.json").exists()
    assert len(responses.calls) == llamadas  # la segunda llamada no hace peticiones
    assert responses.calls[0].request.headers["User-Agent"].startswith("cpd-viabilidad")


@responses.activate
def test_descargar_falla_con_error_claro_si_ningun_servidor_responde(sin_esperas):
    for endpoint in infraestructura.ENDPOINTS_OVERPASS:
        responses.post(endpoint, body=requests.ConnectionError("caído"))

    with pytest.raises(infraestructura.OverpassError):
        infraestructura.descargar()
