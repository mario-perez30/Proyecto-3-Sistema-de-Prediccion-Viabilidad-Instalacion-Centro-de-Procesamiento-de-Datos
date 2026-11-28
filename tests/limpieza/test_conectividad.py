"""Cobertura de banda ancha por municipio: último año, descarte de códigos y recorte a [0, 1]."""

from __future__ import annotations

from typing import Any

import pandas as pd

from p3_planificacion_cpd.limpieza.conectividad import cobertura_por_municipio

CFG: dict[str, Any] = {"codigos_descartar": ["48916"], "rango": [0.0, 1.0]}


def _cobertura(filas: list[tuple[str, int, float, float, float]]) -> pd.DataFrame:
    """Tabla de cobertura sintética: (cod_ine, año, ftth, 100 Mbps, 1 Gbps)."""
    return pd.DataFrame(filas, columns=["cod_ine", "anio", "pct_ftth", "pct_100mbps", "pct_1gbps"])


def test_descarta_el_codigo_48916_y_lo_devuelve_en_la_lista():
    # Arrange
    cobertura = _cobertura([("01001", 2025, 0.9, 0.8, 0.5), ("48916", 2025, 0.1, 0.1, 0.1)])

    # Act
    tabla, descartados = cobertura_por_municipio(cobertura, pd.Series(["01001"]), CFG)

    # Assert
    assert descartados == ["48916"]
    assert tabla["cod_ine"].tolist() == ["01001"]


def test_recorta_fracciones_fuera_del_rango_a_0_y_1():
    # Arrange
    cobertura = _cobertura([("01001", 2025, 1.3, -0.2, 0.5)])

    # Act
    tabla, _ = cobertura_por_municipio(cobertura, pd.Series(["01001"]), CFG)

    # Assert
    fila = tabla.iloc[0]
    assert fila["cobertura_ftth"] == 1.0
    assert fila["cobertura_100mbps"] == 0.0
    assert fila["cobertura_1gbps"] == 0.5


def test_usa_el_ultimo_anio_de_cada_municipio():
    # Arrange
    cobertura = _cobertura([("01001", 2023, 0.1, 0.1, 0.1), ("01001", 2025, 0.9, 0.8, 0.7)])

    # Act
    tabla, _ = cobertura_por_municipio(cobertura, pd.Series(["01001"]), CFG)

    # Assert
    assert tabla.iloc[0]["cobertura_ftth"] == 0.9
    assert tabla.iloc[0]["cobertura_1gbps"] == 0.7


def test_municipio_sin_dato_no_aparece_en_la_tabla():
    # Arrange
    cobertura = _cobertura([("01001", 2025, 0.9, 0.8, 0.7)])

    # Act
    tabla, _ = cobertura_por_municipio(cobertura, pd.Series(["01001", "01002"]), CFG)

    # Assert: al unir por cod_ine, 01002 quedará a NaN
    assert set(tabla["cod_ine"]) == {"01001"}
