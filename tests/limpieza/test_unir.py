"""Validación de la tabla silver y comprobaciones sobre la salida real (si existe)."""

from __future__ import annotations

import pandas as pd
import pytest

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.limpieza.unir import COLUMNA_CLAVE, validar_tabla

COLUMNAS_OBLIGATORIAS = [
    "cod_ccaa_ine",
    "pct_renovable",
    "salario_medio_eur",
    "salario_medio_imputado",
    "pct_estudios_superiores",
    "precio_suelo_urbano_eur_m2",
    "precio_suelo_imputado",
    "precio_agua_eur_m3",
    "cobertura_ftth",
    "cobertura_100mbps",
    "cobertura_1gbps",
    "dist_ixp_km",
    "temp_media_anual",
    "dist_estacion_km",
]


def _municipios(codigos: list[str]) -> pd.DataFrame:
    """Mapa municipal sintético con solo el código."""
    return pd.DataFrame({COLUMNA_CLAVE: codigos})


def test_validar_acepta_una_fila_por_municipio():
    # Arrange
    tabla = pd.DataFrame({COLUMNA_CLAVE: ["01001", "01002"]})

    # Act / Assert: no lanza
    validar_tabla(tabla, _municipios(["01001", "01002"]))


def test_validar_falla_si_hay_cod_ine_duplicado():
    # Arrange
    tabla = pd.DataFrame({COLUMNA_CLAVE: ["01001", "01001"]})

    # Act / Assert
    with pytest.raises(ValueError, match="duplicados"):
        validar_tabla(tabla, _municipios(["01001", "01002"]))


def test_validar_falla_si_hay_cod_ine_huerfano():
    # Arrange
    tabla = pd.DataFrame({COLUMNA_CLAVE: ["01001", "99999"]})

    # Act / Assert
    with pytest.raises(ValueError, match="huérfanos"):
        validar_tabla(tabla, _municipios(["01001", "01002"]))


def test_validar_falla_si_falta_un_municipio():
    # Arrange
    tabla = pd.DataFrame({COLUMNA_CLAVE: ["01001"]})

    # Act / Assert
    with pytest.raises(ValueError, match="Faltan"):
        validar_tabla(tabla, _municipios(["01001", "01002"]))


def test_salida_real_tiene_8131_filas_sin_duplicados_ni_huerfanos_y_columnas_clave():
    # Arrange
    ruta = rutas.SILVER / "indicadores.parquet"
    municipios_ruta = rutas.SILVER / "geo" / "municipios.parquet"
    if not ruta.is_file() or not municipios_ruta.is_file():
        pytest.skip("Falta la salida de la capa silver (datos fuera de git)")
    tabla = pd.read_parquet(ruta)
    municipios = pd.read_parquet(municipios_ruta, columns=[COLUMNA_CLAVE])

    # Act / Assert
    assert len(tabla) == len(municipios) == 8131
    validar_tabla(tabla, municipios)
    assert set(COLUMNAS_OBLIGATORIAS) <= set(tabla.columns)
    assert tabla["cobertura_ftth"].between(0, 1).all()
    assert "48916" not in set(tabla[COLUMNA_CLAVE])


def test_con_fichero_de_clima_presente_el_municipio_recibe_su_estacion():
    # Arrange: la rama «fichero presente» se prueba con entradas sintéticas (sin tocar bronze)
    from p3_planificacion_cpd.config import cargar_yaml
    from p3_planificacion_cpd.limpieza.unir import Entradas, _clima_municipio

    cfg = cargar_yaml("limpieza")
    clima_tabla = pd.DataFrame(
        {
            "indicativo": ["X1"],
            "temp_media_anual": [14.0],
            "temp_max_abs": [38.0],
            "dias_calor": [90.0],
        }
    )
    inventario = pd.DataFrame(
        {
            "indicativo": ["X1"],
            "latitud_dec": [40.42],
            "longitud_dec": [-3.70],
            "altitud_m": [650.0],
        }
    )
    entradas = Entradas(
        municipios=pd.DataFrame(),
        indicadores_geo=pd.DataFrame(),
        fuentes={"aemet_inventario": inventario},
        clima=clima_tabla,
    )
    base = pd.DataFrame({"cod_ine": ["28079"], "lat": [40.4168], "lon": [-3.7038]})

    # Act
    resultado = _clima_municipio(base, entradas, cfg)

    # Assert
    fila = resultado.iloc[0]
    assert fila["estacion_aemet_cod"] == "X1"
    assert fila["temp_media_anual"] == pytest.approx(14.0)
    assert fila["dias_calor"] == pytest.approx(90.0)
