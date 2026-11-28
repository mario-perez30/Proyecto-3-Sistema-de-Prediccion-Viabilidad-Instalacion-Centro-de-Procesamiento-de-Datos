"""Tests de la ingesta de sismicidad: parser del Anejo 1 de la NCSR-02 con líneas simuladas."""

from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import responses

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import sismicidad

CIUDADES = frozenset({"CIUDAD DE CEUTA", "CIUDAD DE MELILLA"})
INCOMPLETOS = frozenset({"CRUÏLLES, MONELLS I SANT"})


def _parsear(lineas: list[str]) -> sismicidad._ParserAnejo:
    """Pasa las líneas por el parser y finaliza, como hace `extraer_tabla`."""
    parser = sismicidad._ParserAnejo(ciudades_autonomas=CIUDADES, nombres_incompletos=INCOMPLETOS)
    for linea in lineas:
        parser.procesar(linea)
    parser.finalizar()
    return parser


def test_convierte_fila_con_provincia_activa_y_decimales_con_coma() -> None:
    # Arrange
    lineas = ["PROVINCIA DE ALMERÍA", "ABLA 0,14 (1,0)", "ALBOX 0,13 (1,0)"]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert parser.filas == [
        {"provincia": "ALMERÍA", "municipio": "ABLA", "ab_g": 0.14, "coef_contribucion_k": 1.0},
        {"provincia": "ALMERÍA", "municipio": "ALBOX", "ab_g": 0.13, "coef_contribucion_k": 1.0},
    ]


def test_une_nombre_partido_en_dos_lineas_por_espacio() -> None:
    # Arrange
    lineas = ["PROVINCIA DE HUELVA", "VILLANUEVA DE", "LOS CASTILLEJOS 0,11 (1,3)"]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert parser.filas[0]["municipio"] == "VILLANUEVA DE LOS CASTILLEJOS"
    assert parser.filas[0]["coef_contribucion_k"] == 1.3


def test_une_nombre_con_barra_sin_espacio_intermedio() -> None:
    # Arrange
    lineas = [
        "PROVINCIA DE ALICANTE/ALACANT",
        "SAN VICENTE DEL RASPEIG/",
        "SANT VICENT DEL RASPEIG 0,13 (1,0)",
    ]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert parser.filas[0]["municipio"] == "SAN VICENTE DEL RASPEIG/SANT VICENT DEL RASPEIG"


def test_usa_el_nombre_de_la_ciudad_autonoma_como_su_provincia() -> None:
    # Arrange
    lineas = ["PROVINCIA DE ÁLAVA", "CIUDAD DE CEUTA", "0,05 (1,2)"]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert parser.filas == [
        {
            "provincia": "CIUDAD DE CEUTA",
            "municipio": "CIUDAD DE CEUTA",
            "ab_g": 0.05,
            "coef_contribucion_k": 1.2,
        }
    ]


def test_descarta_nombre_incompleto_sin_contaminar_la_fila_siguiente() -> None:
    # Arrange
    lineas = ["PROVINCIA DE BARCELONA", "CRUÏLLES, MONELLS I SANT", "SADURNÍ DE L'HEURA 0,07 (1,0)"]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert [fila["municipio"] for fila in parser.filas] == ["SADURNÍ DE L'HEURA"]
    assert any("incompleto descartado" in anomalia for anomalia in parser.anomalias)


def test_ignora_cabeceras_pies_y_titulos_del_anejo() -> None:
    # Arrange
    lineas = [
        "BOEnúm.244 Viernes 11",
        "ANEJO 1. VALORES DE LA ACEL",
        "CON a ≥≥≥≥0,04 g, ORGANIZADO P",
        "b",
        "Municipio a/g k",
        "1 octubre 2002 35949",
        "PROVINCIA DE CÁDIZ",
        "ALGAR 0,06 (1,1)",
    ]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert [fila["municipio"] for fila in parser.filas] == ["ALGAR"]
    assert parser.anomalias == []


def test_cabecera_de_comunidad_no_se_une_al_municipio_siguiente() -> None:
    # Arrange
    lineas = ["ARAGÓN", "PROVINCIA DE HUESCA", "ABIEGO 0,04 (1,0)"]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert parser.filas[0]["municipio"] == "ABIEGO"
    assert parser.anomalias == []


def test_no_emite_fila_sin_provincia_y_lo_registra_como_anomalia() -> None:
    # Arrange
    lineas = ["ABLA 0,14 (1,0)"]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert parser.filas == []
    assert any("sin provincia" in anomalia for anomalia in parser.anomalias)


def test_registra_nombre_sin_valor_al_final_del_anejo() -> None:
    # Arrange
    lineas = ["PROVINCIA DE CÁDIZ", "ALGAR 0,06 (1,1)", "NOMBRE PARTIDO"]

    # Act
    parser = _parsear(lineas)

    # Assert
    assert len(parser.filas) == 1
    assert any("sin valor al final" in anomalia for anomalia in parser.anomalias)


@pytest.fixture
def bronze_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirige `data/bronze` a una carpeta temporal."""
    monkeypatch.setattr(rutas, "BRONZE", tmp_path)
    return tmp_path


@pytest.fixture
def tabla_simulada(monkeypatch: pytest.MonkeyPatch) -> pd.DataFrame:
    """Sustituye la extracción del PDF por una tabla fija (el PDF real no va en los tests)."""
    tabla = pd.DataFrame(
        [{"provincia": "ALMERÍA", "municipio": "ABLA", "ab_g": 0.14, "coef_contribucion_k": 1.0}],
        columns=sismicidad.COLUMNAS_TABLA,
    )
    monkeypatch.setattr(sismicidad, "extraer_tabla", lambda pdf, config: tabla)
    return tabla


@responses.activate
def test_descargar_guarda_pdf_tabla_y_meta(
    bronze_temporal: Path, tabla_simulada: pd.DataFrame
) -> None:
    # Arrange
    config: dict[str, Any] = cargar_yaml(sismicidad.CONFIG_FUENTE)
    responses.get(config["url_pdf"], body=b"%PDF-1.4 simulado")

    # Act
    carpeta = sismicidad.descargar()

    # Assert
    assert carpeta == bronze_temporal / "sismicidad"
    assert (carpeta / config["ficheros"]["pdf"]).read_bytes() == b"%PDF-1.4 simulado"
    tabla = pd.read_parquet(carpeta / config["ficheros"]["tabla"])
    assert tabla.equals(tabla_simulada)
    assert (carpeta / "_meta.json").is_file()


@responses.activate
def test_descargar_no_repite_peticiones_si_la_tabla_ya_existe(
    bronze_temporal: Path, tabla_simulada: pd.DataFrame
) -> None:
    # Arrange
    config: dict[str, Any] = cargar_yaml(sismicidad.CONFIG_FUENTE)
    responses.get(config["url_pdf"], body=b"%PDF-1.4 simulado")
    sismicidad.descargar()
    llamadas_previas = len(responses.calls)

    # Act
    sismicidad.descargar()

    # Assert
    assert len(responses.calls) == llamadas_previas
