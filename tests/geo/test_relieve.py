"""Tests de la pendiente (Horn, celda corregida por latitud), la caché por tesela y la zonal."""

from __future__ import annotations

import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from p3_planificacion_cpd.geo import relieve

METROS_LON = 111320.0
METROS_LAT = 110540.0
CFG = {
    "factor_remuestreo": 2,
    "tam_tesela_px": 8,
    "margen_px": 1,
    "metros_por_grado_lon": METROS_LON,
    "metros_por_grado_lat": METROS_LAT,
}


def test_media_por_bloques_promedia_cada_cuadrado_2x2():
    matriz = np.array([[1, 3, 0, 0], [5, 7, 0, 4]], dtype=np.float32)

    resultado = relieve.media_por_bloques(matriz, 2)

    assert resultado.tolist() == [[4.0, 1.0]]


def test_media_por_bloques_rechaza_formas_no_divisibles():
    with pytest.raises(ValueError, match="divisible"):
        relieve.media_por_bloques(np.zeros((3, 4), dtype=np.float32), 2)


def test_pendiente_norte_sur_de_un_plano_al_10_por_ciento():
    res = 0.001
    filas = np.arange(6)
    lat = 40.0 - filas * res
    z = np.tile((filas * res * METROS_LAT * 0.10)[:, None], (1, 6))

    pendiente = relieve.pendiente_pct(z, lat, res, METROS_LON, METROS_LAT)

    assert pendiente.shape == (4, 4)
    assert np.allclose(pendiente, 10.0, rtol=1e-4)


def test_pendiente_este_oeste_usa_el_coseno_de_la_latitud():
    res = 0.001
    lat = np.full(6, 60.0)  # a 60 grados cada grado de longitud mide la mitad
    columnas = np.arange(6)
    dx_m = res * METROS_LON * math.cos(math.radians(60.0))
    z = np.tile(columnas * dx_m * 0.20, (6, 1))

    pendiente = relieve.pendiente_pct(z, lat, res, METROS_LON, METROS_LAT)

    assert np.allclose(pendiente, 20.0, rtol=1e-4)


def test_pendiente_de_terreno_plano_es_cero():
    pendiente = relieve.pendiente_pct(
        np.full((5, 5), 650.0), np.linspace(41, 40.9, 5), 0.001, METROS_LON, METROS_LAT
    )

    assert np.all(pendiente == 0.0)


@pytest.mark.parametrize(
    ("celda", "d_lat", "d_lon", "esperada"),
    [
        ("N40_00_W004_00", 1, 1, "N41_00_W003_00"),
        ("N40_00_W001_00", 0, 1, "N40_00_E000_00"),
        ("N40_00_E000_00", 0, -1, "N40_00_W001_00"),
        ("N40_00_E003_00", -1, 0, "N39_00_E003_00"),
    ],
)
def test_celda_vecina_cruza_el_meridiano_de_greenwich(celda, d_lat, d_lon, esperada):
    assert relieve.celda_vecina(celda, d_lat, d_lon) == esperada


def _escribir_dem(carpeta: Path, celda: str, lon_oeste: int, lat_sur: int, tam: int) -> None:
    """Tesela sintética: plano que sube hacia el este un 10 % (celdas de 1/tam grados)."""
    res = 1.0 / tam
    columnas = lon_oeste + np.arange(tam) * res
    cos_lat = math.cos(math.radians(lat_sur + 0.5))
    fila = 0.10 * (columnas + 4.0) * METROS_LON * cos_lat
    z = np.tile(fila, (tam, 1))
    transform = from_origin(lon_oeste - res / 2, lat_sur + 1 + res / 2, res, res)
    with rasterio.open(
        carpeta / relieve.nombre_tesela(celda),
        "w",
        driver="GTiff",
        width=tam,
        height=tam,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
    ) as ds:
        ds.write(z.astype(np.float32), 1)


def test_la_pendiente_en_la_costura_entre_teselas_no_se_trunca(tmp_path):
    dem, cache = tmp_path / "dem", tmp_path / "cache"
    dem.mkdir()
    _escribir_dem(dem, "N40_00_W004_00", -4, 40, CFG["tam_tesela_px"])
    _escribir_dem(dem, "N40_00_W003_00", -3, 40, CFG["tam_tesela_px"])

    nuevas = relieve.generar_pendientes(dem, cache, ["N40_00_W004_00", "N40_00_W003_00"], CFG)

    assert nuevas == ["N40_00_W004_00", "N40_00_W003_00"]
    with rasterio.open(cache / "N40_00_W004_00.tif") as oeste:
        pendiente_oeste = oeste.read(1)
    with rasterio.open(cache / "N40_00_W003_00.tif") as este:
        pendiente_este = este.read(1)
    assert pendiente_oeste.shape == (4, 4)
    # Columna junto a la costura: sin margen saldría una pendiente enorme (vecina a 0 m).
    # Se excluyen la primera y la última fila: lindan con teselas inexistentes (mar a 0 m).
    assert np.allclose(pendiente_oeste[1:-1, -1], 10.0, rtol=0.05)
    assert np.allclose(pendiente_este[1:-1, 0], 10.0, rtol=0.05)


def test_generar_pendientes_es_reanudable(tmp_path):
    dem, cache = tmp_path / "dem", tmp_path / "cache"
    dem.mkdir()
    _escribir_dem(dem, "N40_00_W004_00", -4, 40, CFG["tam_tesela_px"])
    relieve.generar_pendientes(dem, cache, ["N40_00_W004_00"], CFG)

    nuevas = relieve.generar_pendientes(dem, cache, ["N40_00_W004_00"], CFG)

    assert nuevas == []


def test_estadisticas_zonales_cuentan_celdas_suma_y_llanas():
    pendiente = np.array(
        [[1.0, 2.0, 9.0, 9.0], [3.0, 8.0, 9.0, 9.0], [0.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]],
        dtype=np.float32,
    )
    transform = from_origin(0, 4, 1, 1)  # celdas de 1 x 1, esquina superior izquierda (0, 4)

    resultado = relieve.estadisticas_zonales_tesela(
        pendiente, transform, [box(0, 2, 2, 4), box(10, 10, 11, 11)], umbral_llano_pct=5.0
    )

    assert resultado[0].tolist() == [4.0, 14.0, 3.0]  # 1+2+3+8, tres celdas < 5
    assert resultado[1].tolist() == [0.0, 0.0, 0.0]  # fuera de la tesela


def _escribir_pendiente(ruta: Path, x0: float, valor: float) -> None:
    with rasterio.open(
        ruta,
        "w",
        driver="GTiff",
        width=2,
        height=2,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(x0, 2, 1, 1),
    ) as ds:
        ds.write(np.full((2, 2), valor, dtype=np.float32), 1)


def test_zonal_un_municipio_repartido_en_dos_teselas_suma_ambas(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    _escribir_pendiente(cache / "A.tif", 0.0, 2.0)
    _escribir_pendiente(cache / "B.tif", 2.0, 10.0)
    municipios = gpd.GeoDataFrame(
        {"cod_ine": ["00001", "00002"], "lon": [1.0, 3.0], "lat": [1.0, 1.0]},
        geometry=[box(0, 0, 4, 2), box(2.2, 0.2, 2.4, 0.4)],  # el 2.º no contiene ningún centro
        crs="EPSG:4326",
    )

    tabla = relieve.estadistica_zonal(municipios, cache, umbral_llano_pct=5.0).set_index("cod_ine")

    assert tabla.loc["00001", "pendiente_media_pct"] == pytest.approx(6.0)
    assert tabla.loc["00001", "pct_terreno_llano"] == pytest.approx(50.0)
    # Municipio menor que una celda: toma la celda de su punto representativo (tesela B).
    assert tabla.loc["00002", "pendiente_media_pct"] == pytest.approx(10.0)
    assert tabla.loc["00002", "pct_terreno_llano"] == 0.0
