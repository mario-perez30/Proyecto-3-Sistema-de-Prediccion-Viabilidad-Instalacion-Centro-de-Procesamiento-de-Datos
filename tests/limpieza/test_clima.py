"""Clima por municipio con estaciones AEMET sintéticas: vecino con dato, corrección y pendiente."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd.limpieza.clima import (
    clima_pendiente_nan,
    clima_por_municipio,
    corregir_temperatura,
    estaciones_con_dato,
)

RADIO_KM = 6371.0088
GRADIENTE = -0.0065
CFG: dict[str, Any] = {
    "columnas_fichero": ["indicativo", "temp_media_anual", "temp_max_abs", "dias_calor"],
    "columnas_inventario": ["indicativo", "latitud_dec", "longitud_dec", "altitud_m"],
    "gradiente_temp_c_por_m": GRADIENTE,
    "columna_altitud_municipio": "altitud_municipio_m",
}


def _clima() -> pd.DataFrame:
    """Tres estaciones: A (la más cercana) sin temperatura, B y C con dato."""
    return pd.DataFrame(
        {
            "indicativo": ["A", "B", "C"],
            "temp_media_anual": [np.nan, 15.0, 22.0],
            "temp_max_abs": [np.nan, 35.0, 40.0],
            "dias_calor": [np.nan, 60.0, 120.0],
        }
    )


def _inventario() -> pd.DataFrame:
    """Coordenadas y altitud de A (muy cerca del municipio), B (0,1° al norte) y C (lejos)."""
    return pd.DataFrame(
        {
            "indicativo": ["A", "B", "C"],
            "latitud_dec": [40.401, 40.5, 38.0],
            "longitud_dec": [-3.701, -3.7, -1.0],
            "altitud_m": [600.0, 300.0, 50.0],
        }
    )


def _municipio(altitud: float | None = None) -> pd.DataFrame:
    """Municipio sintético en (40.4, -3.7) con altitud opcional."""
    tabla = pd.DataFrame({"cod_ine": ["28001"], "lat": [40.4], "lon": [-3.7]})
    if altitud is not None:
        tabla["altitud_municipio_m"] = [altitud]
    return tabla


def test_estacion_sin_temperatura_se_excluye_y_gana_la_siguiente_mas_cercana():
    # Arrange
    estaciones = estaciones_con_dato(_clima(), _inventario(), CFG)

    # Act
    resultado = clima_por_municipio(_municipio(), estaciones, CFG, RADIO_KM)

    # Assert: A está más cerca pero no tiene dato, así que gana B (0,1° al norte ≈ 11 km)
    fila = resultado.iloc[0]
    assert fila["estacion_aemet_cod"] == "B"
    assert fila["dist_estacion_km"] == pytest.approx(11.12, abs=0.05)
    assert fila["temp_media_anual"] == pytest.approx(15.0)


def test_sin_altitud_municipal_la_temperatura_no_se_corrige():
    # Arrange
    estaciones = estaciones_con_dato(_clima(), _inventario(), CFG)

    # Act
    resultado = clima_por_municipio(_municipio(), estaciones, CFG, RADIO_KM)

    # Assert
    assert resultado.iloc[0]["temp_media_anual"] == pytest.approx(15.0)
    assert resultado.iloc[0]["temp_max_abs"] == pytest.approx(35.0)


def test_con_altitud_municipal_la_temperatura_se_corrige_con_el_gradiente():
    # Arrange: estación B a 300 m, municipio a 1 300 m -> ΔT = -0,0065·1000 = -6,5 °C
    estaciones = estaciones_con_dato(_clima(), _inventario(), CFG)

    # Act
    resultado = clima_por_municipio(_municipio(altitud=1300.0), estaciones, CFG, RADIO_KM)

    # Assert
    fila = resultado.iloc[0]
    assert fila["temp_media_anual"] == pytest.approx(15.0 - 6.5)
    assert fila["temp_max_abs"] == pytest.approx(35.0 - 6.5)


def test_dias_calor_nunca_se_corrige_por_altitud():
    # Arrange
    estaciones = estaciones_con_dato(_clima(), _inventario(), CFG)

    # Act
    resultado = clima_por_municipio(_municipio(altitud=1300.0), estaciones, CFG, RADIO_KM)

    # Assert
    assert resultado.iloc[0]["dias_calor"] == pytest.approx(60.0)


def test_altitud_municipal_ausente_en_un_municipio_no_corrige_ese_municipio():
    # Arrange: dos municipios, uno con altitud NaN
    municipios = pd.DataFrame(
        {
            "cod_ine": ["28001", "28002"],
            "lat": [40.4, 40.4],
            "lon": [-3.7, -3.7],
            "altitud_municipio_m": [1300.0, np.nan],
        }
    )
    estaciones = estaciones_con_dato(_clima(), _inventario(), CFG)

    # Act
    resultado = clima_por_municipio(municipios, estaciones, CFG, RADIO_KM).set_index("cod_ine")

    # Assert
    assert resultado.loc["28001", "temp_media_anual"] == pytest.approx(8.5)
    assert resultado.loc["28002", "temp_media_anual"] == pytest.approx(15.0)


def test_corregir_temperatura_aplica_la_formula_del_gradiente():
    # Arrange
    temperatura = pd.Series([10.0])
    altitud_estacion = pd.Series([0.0])
    altitud_municipio = pd.Series([1000.0])

    # Act
    corregida = corregir_temperatura(temperatura, altitud_estacion, altitud_municipio, GRADIENTE)

    # Assert: 10 + (-0,0065)·1000 = 3,5
    assert corregida.iloc[0] == pytest.approx(3.5)


def test_sin_estaciones_con_dato_lanza_error():
    # Arrange
    sin_datos = _clima().assign(temp_media_anual=np.nan)

    # Act / Assert
    with pytest.raises(ValueError, match="estaciones"):
        clima_por_municipio(
            _municipio(), estaciones_con_dato(sin_datos, _inventario(), CFG), CFG, RADIO_KM
        )


def test_fichero_de_clima_sin_columna_requerida_falla_con_mensaje_claro():
    # Arrange
    sin_dias_calor = _clima().drop(columns="dias_calor")

    # Act / Assert
    with pytest.raises(ValueError, match="dias_calor"):
        estaciones_con_dato(sin_dias_calor, _inventario(), CFG)


def test_pendiente_deja_las_columnas_de_clima_a_nan_para_todos_los_municipios():
    # Arrange
    codigos = pd.Series(["28001", "28002"])

    # Act
    tabla = clima_pendiente_nan(codigos)

    # Assert
    assert tabla["cod_ine"].tolist() == ["28001", "28002"]
    assert (
        tabla[["temp_media_anual", "temp_max_abs", "dias_calor", "dist_estacion_km"]]
        .isna()
        .all()
        .all()
    )
