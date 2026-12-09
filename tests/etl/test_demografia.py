"""Tests de la demografía, la renta y el paro municipales (INE ADRH y SEPE)."""

import pandas as pd
import pytest

from cpd.etl import demografia

CABECERA_ADRH = "﻿Municipios;Distritos;Secciones;Indicadores demográficos;Periodo;Total\n"


def _adrh(tmp_path, filas: list[str]):
    ruta = tmp_path / "adrh.csv"
    ruta.write_text(CABECERA_ADRH + "\n".join(filas) + "\n", encoding="utf-8")
    return ruta


def test_solo_las_filas_sin_distrito_ni_seccion_son_municipales():
    assert demografia._es_fila_municipal("28079 Madrid;;;Población;2024;3.414.246")
    assert not demografia._es_fila_municipal("28079 Madrid;2807901;;Población;2024;1")


def test_leer_adrh_entiende_miles_y_decimales_y_toma_el_ultimo_anio(tmp_path):
    ruta = _adrh(
        tmp_path,
        [
            "28079 Madrid;;;Población;2024;3.414.246",
            "28079 Madrid;;;Porcentaje de población de 65 y más años;2024;20,3",
            "28079 Madrid;;;Porcentaje de población de 65 y más años;2023;19,9",
            "28079 Madrid;;;Tamaño medio del hogar;2024;2,5",  # no se usa
            "01001 Alegría-Dulantzi;;;Población;2024;",  # sin dato
            "01001 Alegría-Dulantzi;;;Población;2023;2.900",
        ],
    )

    tabla = demografia.leer_adrh(ruta).set_index("codigo_ine")

    assert tabla.loc["28079", "poblacion_adrh"] == 3_414_246
    assert tabla.loc["28079", "pct_65_mas"] == pytest.approx(20.3)
    assert tabla.loc["01001", "poblacion_adrh"] == 2_900  # el último año con dato
    assert "Tamaño medio del hogar" not in tabla.columns
    assert tabla["poblacion_adrh"].dtype == "float64"


def test_leer_paro_promedia_los_meses_y_trata_menos_de_5(tmp_path):
    ruta = tmp_path / "paro.csv"
    ruta.write_text(
        ";;;;PARO REGISTRADO POR MUNICIPIOS\n"
        "Código mes ;mes;Código de CA;Comunidad Autónoma;Codigo Provincia;Provincia;"
        "Codigo Municipio; Municipio;total Paro Registrado\n"
        "202501;Enero;1;Andalucía;4;Almería;04001;Abla;74\n"
        "202502;Febrero;1;Andalucía;4;Almería;04001;Abla;76\n"
        "202501;Enero;1;Andalucía;4;Almería;04002;Abrucena;<5\n",
        encoding="latin-1",
    )

    paro = demografia.leer_paro(ruta).set_index("codigo_ine")["paro_registrado"]

    assert paro["04001"] == 75
    assert paro["04002"] == demografia.VALOR_MENOS_DE_5


def test_el_paro_se_mide_sobre_la_poblacion_de_18_a_64():
    demo = pd.DataFrame(
        {
            "codigo_ine": ["04001"],
            "poblacion_adrh": [1_000.0],
            "pct_menor_18": [20.0],
            "pct_65_mas": [30.0],
            "edad_media": [45.0],
        }
    )
    renta = pd.DataFrame({"codigo_ine": ["04001"], "renta_neta_persona_eur": [12_000.0]})
    paro = pd.DataFrame({"codigo_ine": ["04001"], "paro_registrado": [50.0]})

    tabla = demografia.combinar(demo, renta, paro)

    assert tabla.loc[0, "paro_registrado_pct"] == pytest.approx(10.0)  # 50 / 500
    assert list(tabla.columns) == demografia.COLUMNAS_SALIDA
