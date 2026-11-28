"""Tests del emparejado de la aceleración sísmica con los municipios (sin red ni datos reales)."""

from __future__ import annotations

import pandas as pd
import pytest

from p3_planificacion_cpd.geo import sismicidad as sis

ARTICULOS = frozenset({"el", "la", "los", "las", "l", "els", "les", "o", "a"})
CFG = {
    "articulos": sorted(ARTICULOS),
    "provincias_alias": {"guipuzcoa": "20"},
    "nombres_alias": {"SEVILLA|NOMBRE ANTIGUO": "41002"},
    "similitud_minima": 0.85,
    "longitud_minima_contencion": 5,
}


@pytest.mark.parametrize(
    ("nombre", "esperadas"),
    [
        ("EJIDO, EL", {"ejido"}),
        ("El Ejido", {"ejido"}),
        ("Ejido (El)", {"ejido"}),
        ("AMETLLA DEL VALLÈS, L'", {"ametlla del valles"}),
        ("L'Ametlla del Vallès", {"ametlla del valles"}),
        ("ALCOY/ALCOI", {"alcoy", "alcoi"}),
        ("BENITACHELL/POBLE NOU DE BENITATXELL,EL", {"benitachell", "poble nou de benitatxell"}),
        ("ROTGLÁ Y CORBERÁ", {"rotgla i corbera"}),
        ("Noáin (Valle de Elorz)", {"noain valle de elorz"}),
        ("ARMUÑA DE ALMANZORA", {"armuna de almanzora"}),
        ("A Coruña", {"coruna"}),
    ],
)
def test_claves_nombre_ignora_acentos_articulos_y_separadores(nombre, esperadas):
    assert sis.claves_nombre(nombre, ARTICULOS) == esperadas


def _municipios() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cod_ine": ["41001", "41002", "41003", "20001", "20002"],
            "nombre": ["El Ejido", "Nombre Moderno", "Torredelcampo", "Donostia", "Zumaia"],
            "cod_provincia": ["41", "41", "41", "20", "20"],
            "provincia": ["Sevilla", "Sevilla", "Sevilla", "Gipuzkoa", "Gipuzkoa"],
        }
    )


def _anejo() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "provincia": ["SEVILLA", "SEVILLA", "SEVILLA", "GUIPÚZCOA", "GUIPÚZCOA"],
            "municipio": [
                "EJIDO, EL",
                "NOMBRE ANTIGUO",
                "TORRE DEL CAMPO",
                "ZUMAIA",
                "DESCONOCIDO",
            ],
            "ab_g": [0.08, 0.06, 0.07, 0.05, 0.04],
        }
    )


def test_emparejar_asigna_ab_y_marca_listados_por_provincia_y_nombre():
    resultado, detalle, sin = sis.emparejar_sismicidad(_municipios(), _anejo(), CFG)

    por_cod = resultado.set_index("cod_ine")
    assert por_cod.loc["41001", "sismicidad_ab_g"] == 0.08
    assert por_cod.loc["41002", "sismicidad_ab_g"] == 0.06  # alias manual
    assert por_cod.loc["41003", "sismicidad_ab_g"] == 0.07  # por similitud
    assert por_cod.loc["20002", "sismicidad_ab_g"] == 0.05  # provincia por alias
    assert detalle.set_index("municipio").loc["TORRE DEL CAMPO", "metodo"] == "similitud"
    assert sin["municipio"].tolist() == ["DESCONOCIDO"]


def test_municipios_no_listados_valen_cero_y_no_estan_listados():
    resultado, _, _ = sis.emparejar_sismicidad(_municipios(), _anejo(), CFG)

    donostia = resultado.set_index("cod_ine").loc["20001"]
    assert donostia["sismicidad_ab_g"] == sis.VALOR_NO_LISTADO
    assert not donostia["sismicidad_listado"]
    assert len(resultado) == 5


def test_el_mismo_nombre_en_otra_provincia_no_se_empareja():
    anejo = pd.DataFrame({"provincia": ["SEVILLA"], "municipio": ["ZUMAIA"], "ab_g": [0.09]})

    resultado, _, sin = sis.emparejar_sismicidad(_municipios(), anejo, CFG)

    assert not resultado["sismicidad_listado"].any()
    assert len(sin) == 1


def test_provincia_sin_codigo_lanza_error():
    anejo = pd.DataFrame({"provincia": ["ATLANTIDA"], "municipio": ["X"], "ab_g": [0.1]})

    with pytest.raises(ValueError, match="sin código INE"):
        sis.emparejar_sismicidad(_municipios(), anejo, CFG)
