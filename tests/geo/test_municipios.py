"""Tests de la capa de municipios (sin red): normalización, CRS, superficie y mapa."""

from __future__ import annotations

import json
import math
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, Polygon, box

from p3_planificacion_cpd.geo import municipios as mun

RADIO_TIERRA_KM = 6371.0088
LADO_GRADOS = 0.1
TOLERANCIA_SUPERFICIE = 0.01  # el cálculo a mano usa esfera; el código usa elipsoide


def _fila(cod, nombre, prov_cod, geometria, prov="Provincia", acom_cod="01", acom="CCAA"):
    return {
        "mun_code": cod,
        "mun_name": nombre,
        "prov_code": prov_cod,
        "prov_name": prov,
        "acom_code": acom_cod,
        "acom_name": acom,
        "geometry": geometria,
    }


def _area_esfera_km2(lon0: float, lat0: float, lado: float) -> float:
    """Área a mano de un rectángulo lon/lat sobre una esfera: R² · Δλ · (sin φ2 − sin φ1)."""
    d_lon = math.radians(lado)
    d_seno = math.sin(math.radians(lat0 + lado)) - math.sin(math.radians(lat0))
    return RADIO_TIERRA_KM**2 * d_lon * d_seno


@pytest.fixture
def cfg() -> dict:
    return mun.cargar_config()


@pytest.fixture
def bruto() -> gpd.GeoDataFrame:
    """GeoJSON mínimo: 3 municipios (península, Canarias, Ceuta-like), un duplicado y ruido."""
    filas = [
        _fila("1001", "Alfa", "01", box(-3.7, 40.4, -3.6, 40.5)),
        _fila(35016, "Beta", "35", box(-15.5, 28.0, -15.4, 28.1), acom_cod="05"),
        _fila("08019", "Gamma", "08", box(2.1, 41.3, 2.2, 41.4)),
        _fila("08019", "Gamma-Gamma", "08", box(2.1, 41.3, 2.2, 41.4)),
        _fila("53001", "Comunidad de terreno", "09", box(0, 0, 0.01, 0.01)),
        _fila("54001", "Isla sin municipio", "54", box(1, 1, 1.01, 1.01)),
    ]
    return gpd.GeoDataFrame(filas, geometry="geometry", crs="EPSG:4326")


def test_normalizar_cod_ine_rellena_con_ceros_a_cinco_digitos():
    serie = pd.Series([1001, "8019", "28079", 1001.0, " 35016 "])

    resultado = mun.normalizar_cod_ine(serie)

    assert resultado.tolist() == ["01001", "08019", "28079", "01001", "35016"]


@pytest.mark.parametrize("malo", ["abc12", "123456", "12.5"])
def test_normalizar_cod_ine_rechaza_valores_no_numericos_o_largos(malo):
    with pytest.raises(ValueError, match="no válidos"):
        mun.normalizar_cod_ine(pd.Series([malo]))


def test_normalizar_devuelve_columnas_de_silver_y_cod_ine_valido(bruto, cfg):
    silver = mun.normalizar_municipios(bruto, cfg)

    assert list(silver.columns) == mun.COLUMNAS_SILVER
    assert silver["cod_ine"].tolist() == ["01001", "08019", "35016"]
    assert silver["cod_ine"].str.fullmatch(r"\d{5}").all()
    assert silver["cod_ine"].is_unique
    assert silver["cod_provincia"].tolist() == ["01", "08", "35"]


def test_normalizar_excluye_comunidades_e_islas_y_deduplica_nombre(bruto, cfg):
    silver = mun.normalizar_municipios(bruto, cfg)

    assert len(silver) == 3
    assert silver.set_index("cod_ine").loc["08019", "nombre"] == "Gamma-Gamma"


def test_normalizar_lanza_si_faltan_campos(bruto, cfg):
    with pytest.raises(ValueError, match="Faltan campos"):
        mun.normalizar_municipios(bruto.drop(columns=["acom_name"]), cfg)


def test_crs_de_salida_es_4326_aunque_la_entrada_este_proyectada(bruto, cfg):
    proyectado = bruto.to_crs("EPSG:25830")

    silver = mun.normalizar_municipios(proyectado, cfg)

    assert silver.crs.to_epsg() == 4326
    assert silver.total_bounds[0] == pytest.approx(-15.5, abs=1e-6)


def test_punto_representativo_cae_dentro_del_poligono_incluso_si_es_concavo(cfg):
    forma_u = Polygon([(0, 0), (3, 0), (3, 3), (2, 3), (2, 1), (1, 1), (1, 3), (0, 3)])
    gdf = gpd.GeoDataFrame(
        [_fila("01001", "U", "01", forma_u)], geometry="geometry", crs="EPSG:4326"
    )

    silver = mun.normalizar_municipios(gdf, cfg)

    fila = silver.iloc[0]
    assert fila.geometry.contains(Point(fila["lon"], fila["lat"]))


def test_superficie_positiva_y_coincide_con_calculo_a_mano_en_tres_municipios(bruto, cfg):
    silver = mun.normalizar_municipios(bruto, cfg).set_index("cod_ine")
    esquinas = {"01001": (-3.7, 40.4), "35016": (-15.5, 28.0), "08019": (2.1, 41.3)}

    assert (silver["superficie_km2"] > 0).all()
    for cod, (lon, lat) in esquinas.items():
        esperada = _area_esfera_km2(lon, lat, LADO_GRADOS)
        assert silver.loc[cod, "superficie_km2"] == pytest.approx(
            esperada, rel=TOLERANCIA_SUPERFICIE
        )


def test_geometrias_invalidas_se_reparan(cfg):
    corbata = Polygon([(0, 0), (1, 1), (1, 0), (0, 1)])  # auto-intersección
    gdf = gpd.GeoDataFrame(
        [_fila("01001", "Lazo", "01", corbata)], geometry="geometry", crs="EPSG:4326"
    )
    assert not gdf.geometry.is_valid.all()

    silver = mun.normalizar_municipios(gdf, cfg)

    assert silver.geometry.is_valid.all()
    assert silver.iloc[0]["superficie_km2"] > 0


def test_mapa_conserva_filas_columnas_y_redondea_coordenadas(bruto, cfg, tmp_path):
    silver = mun.normalizar_municipios(bruto, cfg)
    destino = tmp_path / "mapa.geojson"

    simple = mun.simplificar_para_mapa(silver, tolerancia_m=100, crs_area=cfg["crs_area"])
    mun.escribir_geojson_mapa(simple, destino, decimales=5)

    leido = gpd.read_file(destino)
    assert len(leido) == len(silver)
    assert list(leido.columns) == mun.COLUMNAS_MAPA
    assert leido.geometry.is_valid.all()
    coordenadas = json.loads(destino.read_text(encoding="utf-8"))["features"][0]["geometry"]
    primer_valor = str(coordenadas["coordinates"][0][0][0])
    assert len(primer_valor.split(".")[-1]) <= 5


def test_descarga_es_idempotente_si_el_bruto_ya_existe(tmp_path: Path, monkeypatch):
    (tmp_path / mun.NOMBRE_BRUTO).write_text("{}", encoding="utf-8")

    def sin_red(*args, **kwargs):
        raise AssertionError("no debería descargar")

    monkeypatch.setattr(mun.requests, "get", sin_red)

    ruta = mun.descargar_municipios(carpeta=tmp_path)

    assert ruta == tmp_path / mun.NOMBRE_BRUTO
