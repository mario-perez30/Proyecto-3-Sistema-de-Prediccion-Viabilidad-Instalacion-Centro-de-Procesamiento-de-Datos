"""Precios: suelo urbano por provincia con imputación por vecindad y precio del agua."""

from __future__ import annotations

import pandas as pd
import pytest

from p3_planificacion_cpd.limpieza.precios import precio_agua_nacional, precio_suelo_por_provincia

RADIO_KM = 6371.0088
FILTRO = {"nivel": "provincia", "tipo": "urbano", "operacion": "compra"}


def _municipios_sinteticos() -> pd.DataFrame:
    """Tres provincias: 28 (Madrid), 08 (Barcelona) y 51 (Ceuta, sin dato de suelo)."""
    return pd.DataFrame(
        {
            "cod_ine": ["28001", "28002", "08001", "08002", "51001"],
            "cod_provincia": ["28", "28", "08", "08", "51"],
            "lat": [40.4, 40.5, 41.4, 41.3, 35.9],
            "lon": [-3.7, -3.6, 2.2, 2.1, -5.4],
        }
    )


def _suelo(filas: list[tuple[str, str, str, str, float, int]]) -> pd.DataFrame:
    """Tabla de suelo sintética: (código, nivel, tipo, operación, €/m², año)."""
    return pd.DataFrame(
        filas, columns=["cod_territorial", "nivel", "tipo", "operacion", "eur_m2", "anio"]
    )


def test_provincia_sin_dato_toma_el_precio_de_la_provincia_mas_cercana():
    # Arrange: Ceuta está a unos 500 km de Madrid y a unos 1 000 km de Barcelona
    suelo = _suelo(
        [
            ("28", "provincia", "urbano", "compra", 300.0, 2023),
            ("08", "provincia", "urbano", "compra", 150.0, 2023),
        ]
    )

    # Act
    resultado = precio_suelo_por_provincia(suelo, _municipios_sinteticos(), FILTRO, RADIO_KM)
    resultado = resultado.set_index("cod_provincia")

    # Assert
    assert resultado.loc["51", "precio_suelo_urbano_eur_m2"] == pytest.approx(300.0)
    assert bool(resultado.loc["51", "precio_suelo_imputado"]) is True
    assert bool(resultado.loc["28", "precio_suelo_imputado"]) is False


def test_filtro_descarta_registros_que_no_son_suelo_urbano_de_compra_provincial():
    # Arrange
    suelo = _suelo(
        [
            ("28", "provincia", "urbano", "compra", 300.0, 2023),
            ("28", "provincia", "rustico", "compra", 1.0, 2024),
            ("08", "provincia", "urbano", "compra", 150.0, 2023),
            ("51", "comunidad", "urbano", "compra", 9.0, 2024),
        ]
    )

    # Act
    resultado = precio_suelo_por_provincia(suelo, _municipios_sinteticos(), FILTRO, RADIO_KM)

    # Assert: el valor de 28 es el urbano de compra provincial, no el rústico de 2024
    assert resultado.set_index("cod_provincia").loc["28", "precio_suelo_urbano_eur_m2"] == 300.0


def test_precio_agua_devuelve_el_valor_del_ambito_y_anio_mas_reciente():
    # Arrange
    agua = pd.DataFrame(
        {
            "ambito": ["nacional", "nacional", "otro"],
            "eur_m3": [1.0, 1.09, 7.0],
            "anio": [2023, 2024, 2025],
        }
    )

    # Act
    precio = precio_agua_nacional(agua, "nacional")

    # Assert
    assert precio == pytest.approx(1.09)


def test_precio_agua_sin_ambito_lanza_error():
    # Arrange
    agua = pd.DataFrame({"ambito": ["otro"], "eur_m3": [2.0], "anio": [2024]})

    # Act / Assert
    with pytest.raises(ValueError, match="nacional"):
        precio_agua_nacional(agua, "nacional")
