"""Tests de la sismicidad: parser del anejo 1 (NCSR-02), emparejado con municipios y descarga."""

from __future__ import annotations

import pandas as pd
import pytest
import responses

from cpd import config
from cpd.etl import sismicidad as sis

ARTICULOS = frozenset({"el", "la", "los", "las", "l", "els", "les", "o", "a"})
PARAMETROS = sis.ParametrosEmparejado(
    articulos=ARTICULOS,
    provincias_alias={"guipuzcoa": "20"},
    nombres_alias={"SEVILLA|NOMBRE ANTIGUO": "41002"},
)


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
            "codigo_ine": ["41001", "41002", "41003", "20001", "20002"],
            "nombre": ["El Ejido", "Nombre Moderno", "Torredelcampo", "Donostia", "Zumaia"],
            "cpro": ["41", "41", "41", "20", "20"],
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
    resultado, detalle, sin = sis.emparejar_sismicidad(_municipios(), _anejo(), PARAMETROS)

    por_cod = resultado.set_index("codigo_ine")
    assert por_cod.loc["41001", "sismicidad_ab_g"] == 0.08
    assert por_cod.loc["41002", "sismicidad_ab_g"] == 0.06  # alias manual
    assert por_cod.loc["41003", "sismicidad_ab_g"] == 0.07  # por similitud
    assert por_cod.loc["20002", "sismicidad_ab_g"] == 0.05  # provincia por alias
    assert detalle.set_index("municipio").loc["TORRE DEL CAMPO", "metodo"] == "similitud"
    assert sin["municipio"].tolist() == ["DESCONOCIDO"]


def test_municipios_no_listados_valen_cero_y_no_estan_listados():
    resultado, _, _ = sis.emparejar_sismicidad(_municipios(), _anejo(), PARAMETROS)

    donostia = resultado.set_index("codigo_ine").loc["20001"]
    assert donostia["sismicidad_ab_g"] == sis.VALOR_NO_LISTADO
    assert not donostia["sismicidad_listado"]
    assert len(resultado) == 5


def test_el_mismo_nombre_en_otra_provincia_no_se_empareja():
    anejo = pd.DataFrame({"provincia": ["SEVILLA"], "municipio": ["ZUMAIA"], "ab_g": [0.09]})

    resultado, _, sin = sis.emparejar_sismicidad(_municipios(), anejo, PARAMETROS)

    assert not resultado["sismicidad_listado"].any()
    assert len(sin) == 1


def test_provincia_sin_codigo_lanza_error():
    anejo = pd.DataFrame({"provincia": ["ATLANTIDA"], "municipio": ["X"], "ab_g": [0.1]})

    with pytest.raises(ValueError, match="sin código INE"):
        sis.emparejar_sismicidad(_municipios(), anejo, PARAMETROS)


CIUDADES = frozenset({"CIUDAD DE CEUTA", "CIUDAD DE MELILLA"})
INCOMPLETOS = frozenset({"CRUÏLLES, MONELLS I SANT"})


def _parsear(lineas: list[str]) -> sis._ParserAnejo:
    """Pasa las líneas por el parser y finaliza, como hace `extraer_tabla`."""
    parser = sis._ParserAnejo(ciudades_autonomas=CIUDADES, nombres_incompletos=INCOMPLETOS)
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


@responses.activate
def test_descargar_guarda_pdf_tabla_y_meta_y_no_repite_peticiones(tmp_path, monkeypatch):
    tabla = pd.DataFrame(
        [{"provincia": "ALMERÍA", "municipio": "ABLA", "ab_g": 0.14, "coef_contribucion_k": 1.0}],
        columns=sis.COLUMNAS_TABLA,
    )
    monkeypatch.setattr(sis, "extraer_tabla", lambda pdf: tabla)
    responses.get(sis.URL_PDF, body=b"%PDF-1.4 simulado")

    ruta = sis.descargar(tmp_path)
    sis.descargar(tmp_path)

    assert (tmp_path / sis.NOMBRE_PDF).read_bytes() == b"%PDF-1.4 simulado"
    assert pd.read_parquet(ruta).equals(tabla)
    assert (tmp_path / "_meta.json").is_file()
    assert len(responses.calls) == 1


def test_ejecutar_escribe_una_fila_por_municipio_de_la_tabla_base(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    (tmp_path / "raw" / "sismicidad").mkdir(parents=True)
    (tmp_path / "processed").mkdir()
    _anejo().loc[lambda t: t["municipio"] != "DESCONOCIDO"].to_parquet(
        tmp_path / "raw" / "sismicidad" / sis.NOMBRE_TABLA
    )
    _municipios().to_parquet(tmp_path / "processed" / "municipios.parquet")

    resumen = sis.ejecutar()

    tabla = pd.read_parquet(tmp_path / "processed" / "sismicidad_municipios.parquet")
    assert list(tabla.columns) == ["codigo_ine", "sismicidad_ab_g", "sismicidad_listado"]
    assert len(tabla) == 5
    assert resumen.municipios == 5
    assert resumen.municipios_listados == int(tabla["sismicidad_listado"].sum()) == 3
    assert resumen.ab_maxima_g == 0.08
    # «NOMBRE ANTIGUO» solo tiene alias en los parámetros del test, no en los de producción.
    assert resumen.sin_emparejar == ["SEVILLA|NOMBRE ANTIGUO"]
    assert not resumen.correcto


def test_provincias_con_el_articulo_detras_de_la_coma_del_ine_se_traducen():
    municipios = pd.DataFrame(
        {
            "codigo_ine": ["07001", "35001", "15001"],
            "nombre": ["Alaior", "Agaete", "Abegondo"],
            "cpro": ["07", "35", "15"],
            "provincia": ["Balears, Illes", "Palmas, Las", "Coruña, A"],
        }
    )

    provincias = sis.mapa_provincias(
        municipios, ["ILLES BALEARS", "LAS PALMAS", "A CORUÑA"], sis.ParametrosEmparejado()
    )

    assert provincias == {"ILLES BALEARS": "07", "LAS PALMAS": "35", "A CORUÑA": "15"}
