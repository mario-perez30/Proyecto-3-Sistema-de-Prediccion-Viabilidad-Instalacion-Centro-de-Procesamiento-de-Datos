"""Tests de la ingesta de PeeringDB con respuestas simuladas (sin red)."""

from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import responses

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.ingesta import peeringdb

URL_FAC = "https://www.peeringdb.com/api/fac?country=ES"
URL_IX = "https://www.peeringdb.com/api/ix?country=ES"
URL_IXFAC_62 = "https://www.peeringdb.com/api/ixfac?ix_id=62"


def _fac(id_: int, nombre: str, lat: float | None, lon: float | None) -> dict[str, Any]:
    """Registro mínimo de facility como lo devuelve la API."""
    return {
        "id": id_,
        "name": nombre,
        "city": "Madrid",
        "latitude": lat,
        "longitude": lon,
        "org_name": "Organización de prueba",
        "country": "ES",
    }


@pytest.fixture
def bronze_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirige `data/bronze` a una carpeta temporal para no tocar los datos reales."""
    monkeypatch.setattr(rutas, "BRONZE", tmp_path)
    return tmp_path


@pytest.fixture
def respuestas_api() -> dict[str, Any]:
    """Respuestas simuladas de facilities, IXP e ixfac para un IXP con dos facilities."""
    return {
        "fac": {
            "data": [
                _fac(121, "Espanix Datacenter", 40.46, -3.66),
                _fac(122, "Equinix BA1", 41.35, 2.13),
                _fac(127, "Equinix MD2", 40.54, -3.65),
                _fac(130, "Sin coordenadas", None, None),
            ]
        },
        "ix": {
            "data": [
                {"id": 62, "name": "CATNIX", "city": "Barcelona", "country": "ES"},
                {"id": 63, "name": "ESpanix", "city": "Madrid", "country": "ES"},
            ]
        },
        "ixfac_62": {
            "data": [
                {"id": 914, "ix_id": 62, "fac_id": 122},
                {"id": 915, "ix_id": 62, "fac_id": 999},
            ]
        },
        "ixfac_63": {
            "data": [{"id": 1, "ix_id": 63, "fac_id": 121}, {"id": 2, "ix_id": 63, "fac_id": 127}]
        },
    }


def _registrar_api(respuestas: dict[str, Any]) -> None:
    """Registra en `responses` las URLs de facilities, IXP y los dos IXP con ixfac."""
    responses.get(URL_FAC, json=respuestas["fac"])
    responses.get(URL_IX, json=respuestas["ix"])
    responses.get(URL_IXFAC_62, json=respuestas["ixfac_62"])
    responses.get("https://www.peeringdb.com/api/ixfac?ix_id=63", json=respuestas["ixfac_63"])


def test_construir_facilities_conserva_coordenadas_nulas() -> None:
    # Arrange
    registros = [_fac(121, "Espanix", 40.46, -3.66), _fac(130, "Sin coords", None, None)]

    # Act
    tabla = peeringdb.construir_facilities(registros)

    # Assert
    assert list(tabla.columns) == ["id", "nombre", "ciudad", "lat", "lon", "organizacion"]
    assert len(tabla) == 2
    assert pd.isna(tabla.loc[tabla["id"] == 130, "lat"].iloc[0])


def test_construir_ix_promedia_solo_las_facilities_con_coordenadas() -> None:
    # Arrange
    facilities = peeringdb.construir_facilities(
        [_fac(121, "A", 40.0, -3.0), _fac(127, "B", 42.0, -5.0), _fac(130, "C", None, None)]
    )
    registros_ix = [{"id": 63, "name": "ESpanix", "city": "Madrid"}]
    ixfac = {
        63: [
            {"fac_id": 121},
            {"fac_id": 127},
            {"fac_id": 130},
            {"fac_id": 999},
        ]
    }

    # Act
    tabla = peeringdb.construir_ix(registros_ix, ixfac, facilities)

    # Assert
    fila = tabla.iloc[0]
    assert fila["lat"] == pytest.approx(41.0)
    assert fila["lon"] == pytest.approx(-4.0)
    assert fila["n_facilities_con_coordenadas"] == 2


def test_construir_ix_deja_ubicacion_nula_sin_ixfac() -> None:
    # Arrange
    facilities = peeringdb.construir_facilities([_fac(121, "A", 40.0, -3.0)])
    registros_ix = [{"id": 70, "name": "Sin ubicación", "city": "Valencia"}]

    # Act
    tabla = peeringdb.construir_ix(registros_ix, {}, facilities)

    # Assert
    assert pd.isna(tabla.iloc[0]["lat"])
    assert tabla.iloc[0]["n_facilities_con_coordenadas"] == 0


@responses.activate
def test_descargar_escribe_json_tablas_y_meta(
    bronze_temporal: Path, respuestas_api: dict[str, Any]
) -> None:
    # Arrange
    _registrar_api(respuestas_api)

    # Act
    carpeta = peeringdb.descargar()

    # Assert
    assert carpeta == bronze_temporal / "peeringdb"
    assert (carpeta / "fac_es.json").is_file()
    assert (carpeta / "ix_es.json").is_file()
    assert (carpeta / "ixfac_es.json").is_file()
    facilities = pd.read_parquet(carpeta / "facilities.parquet")
    ix = pd.read_parquet(carpeta / "ix.parquet")
    assert len(facilities) == 4
    assert len(ix) == 2
    assert ix.loc[ix["ix_id"] == 62, "n_facilities_con_coordenadas"].iloc[0] == 1
    assert (carpeta / "_meta.json").is_file()


@responses.activate
def test_descargar_no_repite_peticiones_si_ya_existe_bronze(
    bronze_temporal: Path, respuestas_api: dict[str, Any]
) -> None:
    # Arrange
    _registrar_api(respuestas_api)
    peeringdb.descargar()
    llamadas_previas = len(responses.calls)

    # Act
    peeringdb.descargar()

    # Assert
    assert len(responses.calls) == llamadas_previas


@responses.activate
def test_descargar_con_forzar_vuelve_a_pedir_la_api(
    bronze_temporal: Path, respuestas_api: dict[str, Any]
) -> None:
    # Arrange
    _registrar_api(respuestas_api)
    peeringdb.descargar()
    llamadas_previas = len(responses.calls)

    # Act
    peeringdb.descargar(forzar=True)

    # Assert
    assert len(responses.calls) > llamadas_previas


@responses.activate
def test_falla_si_la_respuesta_no_tiene_clave_data(bronze_temporal: Path) -> None:
    # Arrange
    responses.get(URL_FAC, json={"error": "limite alcanzado"})
    responses.get(URL_IX, json={"data": []})

    # Act / Assert
    with pytest.raises(ValueError, match="fac_es.json|sin clave"):
        peeringdb.descargar()
