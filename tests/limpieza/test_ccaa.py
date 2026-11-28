"""Tabla oficial provincia -> CCAA del INE y derivación de ``cod_ccaa_ine``."""

from __future__ import annotations

import pandas as pd
import pytest

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.limpieza.ccaa import (
    CODIGOS_CCAA,
    asignar_cod_ccaa_ine,
    validar_mapa_provincias,
)

MAPA = cargar_yaml("limpieza")["ccaa_ine"]["provincia_a_ccaa"]


def test_mapa_configurado_tiene_52_provincias_y_las_19_ccaa():
    # Arrange: el mapa viene de config/limpieza.yaml

    # Act
    validar_mapa_provincias(MAPA)

    # Assert
    assert len(MAPA) == 52
    assert set(MAPA.values()) == set(CODIGOS_CCAA)


@pytest.mark.parametrize(
    ("provincia", "ccaa_esperada"),
    [
        ("28", "13"),  # Madrid -> Comunidad de Madrid
        ("08", "09"),  # Barcelona -> Cataluña
        ("35", "05"),  # Las Palmas -> Canarias
        ("38", "05"),  # Santa Cruz de Tenerife -> Canarias
        ("51", "18"),  # Ceuta
        ("52", "19"),  # Melilla
        ("01", "16"),  # Araba -> País Vasco
        ("41", "01"),  # Sevilla -> Andalucía
    ],
)
def test_provincia_se_asigna_a_su_ccaa_oficial(provincia: str, ccaa_esperada: str):
    # Arrange
    provincias = pd.Series([provincia])

    # Act
    resultado = asignar_cod_ccaa_ine(provincias, MAPA)

    # Assert
    assert resultado.iloc[0] == ccaa_esperada


def test_provincia_desconocida_lanza_error_que_la_nombra():
    # Arrange
    provincias = pd.Series(["99", "28"])

    # Act / Assert
    with pytest.raises(ValueError, match="99"):
        asignar_cod_ccaa_ine(provincias, MAPA)


def test_mapa_incompleto_lanza_error():
    # Arrange
    incompleto = {clave: valor for clave, valor in MAPA.items() if clave != "52"}

    # Act / Assert
    with pytest.raises(ValueError, match="52 provincias"):
        validar_mapa_provincias(incompleto)


def test_mapa_que_deja_una_ccaa_sin_provincias_lanza_error():
    # Arrange: Melilla (19) no tiene ninguna provincia que la apunte
    sin_melilla = {clave: ("18" if valor == "19" else valor) for clave, valor in MAPA.items()}

    # Act / Assert
    with pytest.raises(ValueError, match="Faltan CCAA"):
        validar_mapa_provincias(sin_melilla)


def test_codigo_ccaa_derivado_coincide_con_el_de_la_fuente_en_municipios_reales():
    # Arrange
    ruta = rutas.SILVER / "geo" / "municipios.parquet"
    if not ruta.is_file():
        pytest.skip("Falta data/silver/geo/municipios.parquet (datos fuera de git)")
    municipios = pd.read_parquet(ruta, columns=["cod_provincia", "cod_ccaa"])

    # Act
    derivado = asignar_cod_ccaa_ine(municipios["cod_provincia"], MAPA)

    # Assert: la fuente Opendatasoft usa los mismos códigos INE que el mapa
    assert (derivado == municipios["cod_ccaa"]).all()
