"""Fuentes sintéticas del almacén: parquet y GeoParquet pequeños escritos en tmp_path.

Cinco municipios en tres CCAA (13, 09 y 05), dos de ellos con CPD en Madrid y uno en Barcelona.
Las series de REE cubren del 29 de diciembre de 2024 al 3 de enero de 2025.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from p3_planificacion_cpd.almacen.cargar import Fuentes, construir_almacen

CRS_WGS84 = "EPSG:4326"
COLUMNAS_DOBLE = [
    "pct_renovable",
    "salario_medio_eur",
    "pct_estudios_superiores",
    "precio_suelo_urbano_eur_m2",
    "precio_agua_eur_m3",
    "cobertura_ftth",
    "cobertura_100mbps",
    "cobertura_1gbps",
    "dist_subestacion_220kv_km",
    "dist_subestacion_400kv_km",
    "dist_ixp_km",
    "dist_autopista_km",
    "dist_aeropuerto_km",
    "dist_puerto_km",
    "dist_cpd_km",
    "poblacion_50km",
    "crecimiento_10a_pct",
    "pct_suelo_industrial",
    "pct_terreno_llano",
    "pendiente_media_pct",
    "estres_hidrico_score",
    "estres_hidrico_2050",
    "sismicidad_ab_g",
    "dist_estacion_km",
    "temp_media_anual",
    "temp_max_abs",
    "dias_calor",
]
COLUMNAS_BOOLEANAS = [
    "salario_medio_imputado",
    "precio_suelo_imputado",
    "hay_cpd",
    "estres_hidrico_imputado",
    "sismicidad_listado",
]
# (cod_ine, nombre, cod_provincia, provincia, cod_ccaa_ine, lon, lat, pct_renovable,
#  poblacion_50km, n_cpd_existentes)
MUNICIPIOS = [
    ("28001", "Madrid", "28", "Madrid", "13", -3.7, 40.4, 30.0, 6_000_000.0, 2),
    ("28002", "Alcobendas", "28", "Madrid", "13", -3.5, 40.4, 50.0, 4_000_000.0, 0),
    ("08001", "Barcelona", "08", "Barcelona", "09", 2.1, 41.4, 10.0, 3_000_000.0, 1),
    ("08002", "Sabadell", "08", "Barcelona", "09", 2.3, 41.4, 20.0, 1_000_000.0, 0),
    ("35001", "Las Palmas", "35", "Las Palmas", "05", -15.4, 28.1, 70.0, 500_000.0, 0),
]
# (id, nombre, lon, lat, organizacion); sin coordenadas o en el mar no tienen municipio
INSTALACIONES = [
    (1, "CPD Madrid A", -3.7, 40.4, "Operadora A"),
    (2, "CPD Madrid B", -3.75, 40.35, "Operadora B"),
    (3, "CPD Barcelona", 2.1, 41.4, "Operadora A"),
    (4, "Sin coordenadas", None, None, "Operadora C"),
    (5, "En el mar", 0.0, 39.0, "Operadora D"),
]
PRECIOS = [
    ("2024-12-30", "PVPC", 100.0, 24),
    ("2024-12-30", "Precio mercado spot", 90.0, 24),
    ("2025-01-01", "PVPC", 60.0, 24),
    ("2025-01-01", "Precio mercado spot", 40.0, 24),
    ("2025-01-02", "PVPC", 80.0, 24),
    ("2025-01-02", "Precio mercado spot", 60.0, 24),
]
DEMANDA = [
    ("2024-12-29", 1000.0),
    ("2024-12-30", 1100.0),
    ("2024-12-31", 1200.0),
    ("2025-01-01", 900.0),
    ("2025-01-02", 950.0),
    ("2025-01-03", 1050.0),
]
LADO_CAJA = 0.2


def _indicadores() -> pd.DataFrame:
    """Tabla de silver/indicadores.parquet con todas las columnas del esquema."""
    filas = pd.DataFrame(
        MUNICIPIOS,
        columns=[
            "cod_ine",
            "nombre",
            "cod_provincia",
            "provincia",
            "cod_ccaa_ine",
            "lon",
            "lat",
            "pct_renovable",
            "poblacion_50km",
            "n_cpd_existentes",
        ],
    )
    filas["superficie_km2"] = 10.0
    for columna in COLUMNAS_DOBLE:
        if columna not in filas:
            filas[columna] = 1.0
    for columna in COLUMNAS_BOOLEANAS:
        filas[columna] = False
    filas["hay_cpd"] = filas["n_cpd_existentes"] > 0
    filas["n_cpd_existentes"] = filas["n_cpd_existentes"].astype("int64")
    filas["estres_hidrico_cat"] = 2
    filas["estres_hidrico_label"] = "Alto"
    filas["estacion_aemet_cod"] = None
    return filas


def _municipios_geo() -> gpd.GeoDataFrame:
    """Un cuadrado de 0,2 grados por municipio, que contiene su punto representativo."""
    mitad = LADO_CAJA / 2
    cajas = [box(lon - mitad, lat - mitad, lon + mitad, lat + mitad) for lon, lat in _puntos()]
    return gpd.GeoDataFrame(
        {"cod_ine": [fila[0] for fila in MUNICIPIOS]}, geometry=cajas, crs=CRS_WGS84
    )


def _puntos() -> list[tuple[float, float]]:
    """Punto representativo (lon, lat) de cada municipio, en el orden de MUNICIPIOS."""
    return [(fila[5], fila[6]) for fila in MUNICIPIOS]


def _instalaciones() -> pd.DataFrame:
    """Tabla de bronze/peeringdb/facilities.parquet."""
    return pd.DataFrame(
        INSTALACIONES, columns=["id", "nombre", "lon", "lat", "organizacion"]
    ).assign(ciudad="ciudad")


def _ree(filas: list[tuple], columnas: list[str]) -> pd.DataFrame:
    """Tabla de REE con la fecha como TIMESTAMP, igual que la ingesta."""
    tabla = pd.DataFrame(filas, columns=columnas)
    tabla["fecha"] = pd.to_datetime(tabla["fecha"])
    return tabla


@pytest.fixture(scope="module")
def fuentes_sinteticas(tmp_path_factory: pytest.TempPathFactory) -> Fuentes:
    """Escribe las fuentes sintéticas y devuelve sus rutas."""
    carpeta = tmp_path_factory.mktemp("fuentes")
    (carpeta / "geo").mkdir()
    (carpeta / "ree").mkdir()
    (carpeta / "peeringdb").mkdir()
    fuentes = Fuentes(
        indicadores=carpeta / "indicadores.parquet",
        municipios_geo=carpeta / "geo" / "municipios.parquet",
        precios=carpeta / "ree" / "precios.parquet",
        demanda=carpeta / "ree" / "demanda.parquet",
        facilities=carpeta / "peeringdb" / "facilities.parquet",
    )
    _indicadores().to_parquet(fuentes.indicadores, index=False)
    _municipios_geo().to_parquet(fuentes.municipios_geo, index=False)
    _ree(PRECIOS, ["fecha", "tipo_precio", "precio_eur_mwh", "intervalos"]).to_parquet(
        fuentes.precios, index=False
    )
    _ree(DEMANDA, ["fecha", "demanda_mwh"]).to_parquet(fuentes.demanda, index=False)
    _instalaciones().to_parquet(fuentes.facilities, index=False)
    return fuentes


@pytest.fixture(scope="module")
def almacen_sintetico(
    tmp_path_factory: pytest.TempPathFactory, fuentes_sinteticas: Fuentes
) -> Path:
    """Base DuckDB construida con las fuentes sintéticas (una vez por módulo)."""
    destino = tmp_path_factory.mktemp("almacen") / "almacen.duckdb"
    construir_almacen(destino, fuentes_sinteticas)
    return destino
