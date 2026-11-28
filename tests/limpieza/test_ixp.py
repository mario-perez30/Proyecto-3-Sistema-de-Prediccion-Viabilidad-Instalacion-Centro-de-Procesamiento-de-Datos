"""Corrección de coordenadas de IXP: aplicación, registro, distancias y revisión."""

from __future__ import annotations

import math
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.limpieza.ixp import (
    aplicar_correcciones_ixp,
    distancia_a_ixp_km,
    ixp_a_revisar,
)

RADIO_KM = 6371.0088
MADRID = (40.4168, -3.7038)
BARCELONA = (41.3874, 2.1686)
IRUESTE = (40.602996, -2.916376)
CORRECCIONES: dict[str, dict[str, Any]] = {
    "ESpanix Barcelona Lower LAN": {
        "ciudad": "Barcelona",
        "lat": BARCELONA[0],
        "lon": BARCELONA[1],
        "fuente": "prueba",
    }
}


def _ixp() -> pd.DataFrame:
    """Tres IXP: un ESpanix Barcelona con coordenadas de Irueste, y dos con coordenadas propias."""
    return pd.DataFrame(
        {
            "ix_id": [1, 2, 3],
            "nombre": ["ESpanix Barcelona Lower LAN", "CATNIX", "DE-CIX Madrid"],
            "ciudad": ["Barcelona", "Barcelona", "Madrid"],
            "lat": [IRUESTE[0], 41.378695, 40.478656],
            "lon": [IRUESTE[1], 2.152445, -3.633884],
        }
    )


def _haversine_a_mano(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Haversine escrita a mano (km), para contrastar la función del proyecto."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * RADIO_KM * math.asin(math.sqrt(h))


def test_correccion_cambia_solo_las_coordenadas_del_ixp_indicado():
    # Arrange
    ixp = _ixp()

    # Act
    corregida, _ = aplicar_correcciones_ixp(ixp, CORRECCIONES)

    # Assert
    fila = corregida.set_index("nombre").loc["ESpanix Barcelona Lower LAN"]
    assert fila["lat"] == pytest.approx(BARCELONA[0])
    assert fila["lon"] == pytest.approx(BARCELONA[1])
    assert corregida.set_index("nombre").loc["CATNIX", "lat"] == pytest.approx(41.378695)


def test_registro_guarda_coordenadas_antes_y_despues_con_su_fuente():
    # Arrange / Act
    _, registro = aplicar_correcciones_ixp(_ixp(), CORRECCIONES)

    # Assert
    fila = registro.iloc[0]
    assert fila["lat_antes"] == pytest.approx(IRUESTE[0])
    assert fila["lat_nueva"] == pytest.approx(BARCELONA[0])
    assert fila["fuente"] == "prueba"


def test_correccion_de_un_ixp_inexistente_falla_para_no_perderla_en_silencio():
    # Arrange
    correcciones = {"IXP que no existe": {**CORRECCIONES["ESpanix Barcelona Lower LAN"]}}

    # Act / Assert
    with pytest.raises(ValueError, match="IXP que no existe"):
        aplicar_correcciones_ixp(_ixp(), correcciones)


def test_distancia_a_ixp_usa_la_haversine_y_el_ixp_mas_cercano():
    # Arrange: un municipio en Madrid y el IXP de Barcelona ya corregido
    municipios = pd.DataFrame({"cod_ine": ["28079"], "lat": [MADRID[0]], "lon": [MADRID[1]]})
    corregida, _ = aplicar_correcciones_ixp(_ixp(), CORRECCIONES)

    # Act
    distancia = distancia_a_ixp_km(municipios, corregida, RADIO_KM)

    # Assert: el más cercano es DE-CIX Madrid (a unos 4 km del centro)
    assert distancia[0] == pytest.approx(
        _haversine_a_mano(MADRID, (40.478656, -3.633884)), rel=1e-9
    )


def test_ixp_con_nombre_de_ciudad_y_lejos_de_ella_se_lista_para_revisar():
    # Arrange: el ESpanix de Barcelona sin corregir está a unos 434 km de la ciudad
    ciudades = pd.DataFrame([{"ciudad": "Barcelona", "lat": BARCELONA[0], "lon": BARCELONA[1]}])

    # Act
    revisar = ixp_a_revisar(_ixp(), ciudades, umbral_km=25.0, radio_km=RADIO_KM)

    # Assert
    assert revisar["nombre"].tolist() == ["ESpanix Barcelona Lower LAN"]
    assert revisar["distancia_km"].iloc[0] > 400


def test_ixp_corregido_ya_no_aparece_en_la_revision():
    # Arrange
    corregida, _ = aplicar_correcciones_ixp(_ixp(), CORRECCIONES)
    ciudades = pd.DataFrame([{"ciudad": "Barcelona", "lat": BARCELONA[0], "lon": BARCELONA[1]}])

    # Act
    revisar = ixp_a_revisar(corregida, ciudades, umbral_km=25.0, radio_km=RADIO_KM)

    # Assert
    assert revisar.empty


def test_correcciones_de_config_apuntan_a_municipios_reales_de_su_ciudad():
    # Arrange
    ruta = rutas.SILVER / "geo" / "municipios.parquet"
    if not ruta.is_file():
        pytest.skip("Falta data/silver/geo/municipios.parquet (datos fuera de git)")
    municipios = gpd.read_parquet(ruta).set_index("cod_ine")
    correcciones = cargar_yaml("limpieza")["ixp"]["correcciones"]
    codigo_ciudad = {"Barcelona": "08019", "Madrid": "28079"}

    # Act / Assert: cada punto corregido cae dentro del municipio de la ciudad que declara
    for nombre, correccion in correcciones.items():
        punto = Point(correccion["lon"], correccion["lat"])
        poligono = municipios.loc[codigo_ciudad[correccion["ciudad"]], "geometry"]
        assert poligono.contains(punto), nombre


def test_correcciones_de_config_coinciden_con_ixp_reales_de_peeringdb():
    # Arrange
    ruta = rutas.BRONZE / "peeringdb" / "ix.parquet"
    if not ruta.is_file():
        pytest.skip("Falta data/bronze/peeringdb/ix.parquet (datos fuera de git)")
    ixp = pd.read_parquet(ruta)
    correcciones = cargar_yaml("limpieza")["ixp"]["correcciones"]

    # Act
    corregida, registro = aplicar_correcciones_ixp(ixp, correcciones)

    # Assert: los puntos de Irueste se sustituyen y todas las correcciones quedan registradas
    assert len(registro) == len(correcciones)
    assert np.isfinite(corregida["lat"].dropna()).all()
