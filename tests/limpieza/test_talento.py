"""Talento por CCAA: salario con imputación ponderada por población y % con estudios superiores."""

from __future__ import annotations

import pandas as pd
import pytest

from p3_planificacion_cpd.limpieza.talento import (
    estudios_superiores_por_ccaa,
    poblacion_por_ccaa,
    salario_por_ccaa,
)

MAPA_MINI = {"01": "01", "02": "01", "03": "02"}  # provincias 01 y 02 -> CCAA 01; 03 -> CCAA 02


def _salario(filas: list[tuple[str, float, int]]) -> pd.DataFrame:
    """Tabla de salario sintética: (cod_ccaa, salario, año)."""
    return pd.DataFrame(filas, columns=["cod_ccaa", "salario_medio_anual_eur", "anio"])


def test_poblacion_por_ccaa_suma_solo_el_ultimo_anio():
    # Arrange
    poblacion = pd.DataFrame(
        {
            "cod_ine": ["01001", "02001", "03001", "01001"],
            "poblacion": [100, 50, 200, 999],
            "anio": [2025, 2025, 2025, 2015],
        }
    )

    # Act
    total = poblacion_por_ccaa(poblacion, MAPA_MINI)

    # Assert
    assert total.to_dict() == {"01": 150, "02": 200}


def test_salario_sin_dato_se_imputa_con_media_nacional_ponderada_por_poblacion():
    # Arrange: CCAA 01 con 20 000 € y población 300; CCAA 02 con 40 000 € y población 100
    salario = _salario([("01", 20_000.0, 2024), ("02", 40_000.0, 2024)])
    poblacion = pd.Series({"01": 300, "02": 100, "18": 50, "19": 50}, dtype=float)

    # Act
    resultado = salario_por_ccaa(salario, poblacion).set_index("cod_ccaa_ine")

    # Assert: (20000·300 + 40000·100) / 400 = 25 000
    assert resultado.loc["18", "salario_medio_eur"] == pytest.approx(25_000.0)
    assert bool(resultado.loc["18", "salario_medio_imputado"]) is True


def test_salario_con_dato_conserva_su_valor_y_no_se_marca_como_imputado():
    # Arrange
    salario = _salario([("01", 20_000.0, 2024), ("02", 40_000.0, 2024)])
    poblacion = pd.Series({"01": 300, "02": 100}, dtype=float)

    # Act
    resultado = salario_por_ccaa(salario, poblacion).set_index("cod_ccaa_ine")

    # Assert
    assert resultado.loc["01", "salario_medio_eur"] == pytest.approx(20_000.0)
    assert bool(resultado.loc["01", "salario_medio_imputado"]) is False


def test_salario_usa_el_ultimo_anio_disponible_de_cada_ccaa():
    # Arrange
    salario = _salario([("01", 10.0, 2023), ("01", 30.0, 2024), ("02", 5.0, 2024)])
    poblacion = pd.Series({"01": 1.0, "02": 1.0}, dtype=float)

    # Act
    resultado = salario_por_ccaa(salario, poblacion).set_index("cod_ccaa_ine")

    # Assert
    assert resultado.loc["01", "salario_medio_eur"] == pytest.approx(30.0)


def test_estudios_superiores_filtra_el_nivel_y_toma_el_ultimo_anio():
    # Arrange
    educacion = pd.DataFrame(
        {
            "cod_ccaa": ["01", "01", "01", "02"],
            "nivel": ["educacion_superior", "educacion_superior", "otro", "educacion_superior"],
            "pct_poblacion_16_mas": [25.0, 30.0, 99.0, 40.0],
            "anio": [2024, 2025, 2025, 2025],
        }
    )

    # Act
    resultado = estudios_superiores_por_ccaa(educacion, "educacion_superior").set_index(
        "cod_ccaa_ine"
    )

    # Assert
    assert resultado["pct_estudios_superiores"].to_dict() == {"01": 30.0, "02": 40.0}
