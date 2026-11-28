"""Informe de calidad: nulos, imputados, estadísticos, outliers 1,5·IQR y redacción Markdown."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd.limpieza.calidad import (
    Diagnostico,
    escribir_informe,
    estadisticos_columna,
    redactar_informe,
)


def _tabla() -> pd.DataFrame:
    """Diez valores 1..10 más un 100 (outlier) y una columna de imputación."""
    return pd.DataFrame(
        {
            "valor": [*range(1, 11), 100.0],
            "valor_imputado": [
                True,
                False,
                False,
                False,
                False,
                False,
                False,
                False,
                False,
                False,
                False,
            ],
            "marca": [True] * 11,
            "dato_con_hueco": [1.0, np.nan, *range(3, 12)],
        }
    )


def _diagnostico() -> Diagnostico:
    """Diagnóstico mínimo para redactar el informe."""
    return Diagnostico(
        clima_pendiente=True,
        altitud_aplicada=False,
        codigos_descartados=("48916",),
        correcciones_ixp=pd.DataFrame(),
        ixp_revisar=pd.DataFrame(),
        dist_ixp_recalculadas=3,
        coincidencia_ccaa_pct=100.0,
        imputados={"valor": "valor_imputado"},
    )


def test_cuenta_un_outlier_fuera_de_1_5_iqr():
    # Arrange
    tabla = _tabla()

    # Act
    fila = estadisticos_columna(tabla, "valor", None, factor_iqr=1.5)

    # Assert: Q1 = 3,5, Q3 = 8,5, IQR = 5 -> límite superior 16; solo el 100 queda fuera
    assert fila["outliers"] == 1
    assert fila["maximo"] == 100.0


def test_porcentaje_de_imputados_sale_de_la_columna_marca():
    # Arrange
    tabla = _tabla()

    # Act
    fila = estadisticos_columna(tabla, "valor", "valor_imputado", factor_iqr=1.5)

    # Assert: 1 de 11 imputados
    assert fila["imputados_pct"] == pytest.approx(100.0 / 11)


def test_porcentaje_de_nulos_se_calcula_sobre_todas_las_filas():
    # Arrange
    tabla = _tabla()

    # Act
    fila = estadisticos_columna(tabla, "dato_con_hueco", None, factor_iqr=1.5)

    # Assert
    assert fila["nulos_pct"] == pytest.approx(100.0 / 11)


def test_columna_booleana_no_tiene_estadisticos_numericos():
    # Arrange
    tabla = _tabla()

    # Act
    fila = estadisticos_columna(tabla, "marca", None, factor_iqr=1.5)

    # Assert
    assert fila["minimo"] is None
    assert fila["outliers"] is None


def test_informe_incluye_resumen_columnas_y_notas_en_markdown(tmp_path):
    # Arrange
    tabla = _tabla()
    resumen = {"Filas": "11", "clima_pendiente": "True"}

    # Act
    texto = redactar_informe(tabla, _diagnostico(), resumen, ["Nota de prueba"], 1.5)
    ruta = tmp_path / "calidad.md"
    escribir_informe(texto, ruta)

    # Assert
    assert "# Calidad de datos" in texto
    assert "- **clima_pendiente:** True" in texto
    assert "| columna | tipo |" in texto
    assert "| valor |" in texto
    assert "- Nota de prueba" in texto
    assert ruta.read_text(encoding="utf-8") == texto
