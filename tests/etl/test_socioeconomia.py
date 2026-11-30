import json
from typing import Any

import pandas as pd
import pytest

from cpd.etl import socioeconomia

ANCHO_HOJA = 11


def _serie_ccaa(codigo: str, valor: float, etiquetas: tuple[str, ...], anio: int = 2024) -> dict:
    metadatos = [{"FK_Variable": 70, "Codigo": codigo, "Nombre": "CCAA"}]
    metadatos += [
        {"FK_Variable": 900 + i, "Codigo": "", "Nombre": e} for i, e in enumerate(etiquetas)
    ]
    return {"MetaData": metadatos, "Data": [{"Anyo": anio, "Valor": valor, "Secreto": False}]}


def _filas_xls() -> list[list[Any]]:
    """Hoja mínima con la distribución real: 2023 completo y 2024 con un solo trimestre."""
    filas: list[list[Any]] = [[""] * ANCHO_HOJA for _ in range(socioeconomia.PRIMERA_FILA_DATOS)]
    filas[socioeconomia.FILA_ANIOS][2] = "Año 2023"
    filas[socioeconomia.FILA_ANIOS][6] = "Año 2024"
    for columna, etiqueta in zip(range(2, 7), ["1º", "2º", "3º", "4º", "1º"], strict=True):
        filas[socioeconomia.FILA_TRIMESTRES][columna] = etiqueta
    relleno = ["", "", "", ""]
    datos = [
        ["", "TOTAL NACIONAL", 100.0, 100.0, 100.0, 100.0, 100.0, *relleno],
        ["", "Andalucía", 1.0, 1.0, 1.0, 1.0, 1.0, *relleno],
        ["", "Almería           ", 100.0, 200.0, 300.0, 400.0, 999.0, *relleno],
        ["", "Álava", 10.0, "n.s.", "n.s.", 30.0, 5.0, *relleno],
        ["", "Rioja (La)", 50.0, "n.s.", ".", "n.s.", 5.0, *relleno],
        ["", "Ceuta y Melilla", ".", "n.s.", "n.s.", ".", ".", *relleno],
    ]
    return filas + datos


def test_indicador_por_ccaa_pasa_el_codigo_ine_a_letras_y_filtra_etiquetas():
    series = [
        _serie_ccaa("01", 26000.0, socioeconomia.ETIQUETAS_SALARIO),
        _serie_ccaa("13", 34000.0, socioeconomia.ETIQUETAS_SALARIO),
        _serie_ccaa("09", 1.0, ("Hombres", "Media")),  # otra etiqueta: se ignora
        _serie_ccaa("00", 29000.0, socioeconomia.ETIQUETAS_SALARIO),  # no es comunidad
    ]

    tabla = socioeconomia.indicador_por_ccaa(series, socioeconomia.ETIQUETAS_SALARIO)

    assert dict(zip(tabla["codigo_ccaa"], tabla["valor"], strict=True)) == {
        "AN": 26000.0,
        "MD": 34000.0,
    }


def test_talento_imputa_el_salario_con_la_media_ponderada_por_poblacion():
    salario = pd.DataFrame(
        {"codigo_ccaa": ["AN", "MD"], "anio": [2024, 2024], "valor": [20000.0, 40000.0]}
    )
    educacion = pd.DataFrame({"codigo_ccaa": ["AN"], "anio": [2025], "valor": [30.0]})
    poblacion = pd.Series({"AN": 3.0, "MD": 1.0})

    tabla = socioeconomia.talento_por_ccaa(salario, educacion, poblacion).set_index("codigo_ccaa")

    assert len(tabla) == 19
    assert tabla.loc["CE", "salario_medio_eur"] == pytest.approx(25000.0)
    assert tabla.loc["CE", "salario_medio_imputado"]
    assert not tabla.loc["AN", "salario_medio_imputado"]
    assert tabla.loc["AN", "pct_estudios_superiores"] == 30.0
    assert pd.isna(tabla.loc["MD", "pct_estudios_superiores"])


def test_precio_agua_toma_el_ultimo_anio_de_la_serie_con_la_etiqueta():
    serie = {
        "MetaData": [{"FK_Variable": 1, "Codigo": "", "Nombre": socioeconomia.ETIQUETAS_AGUA[0]}],
        "Data": [
            {"Anyo": 2023, "Valor": 1.0, "Secreto": False},
            {"Anyo": 2024, "Valor": 1.09, "Secreto": False},
            {"Anyo": 2025, "Valor": None, "Secreto": False},
        ],
    }

    tabla = socioeconomia.precio_agua_nacional([serie])

    assert tabla.to_dict("records") == [{"anio": 2024, "precio_agua_eur_m3": 1.09}]


def test_precio_agua_falla_si_no_hay_serie():
    with pytest.raises(ValueError, match="agua"):
        socioeconomia.precio_agua_nacional([])


def test_leer_series_ine_falla_con_mensaje_de_la_api(tmp_path):
    ruta = tmp_path / "t.json"
    ruta.write_text(json.dumps({"status": "Tabla no encontrada"}))

    with pytest.raises(ValueError, match="Tabla no encontrada"):
        socioeconomia.leer_series_ine(ruta)


def test_suelo_usa_el_ultimo_anio_completo_y_la_media_de_sus_trimestres():
    precios, anio = socioeconomia.precios_suelo_xls(_filas_xls())

    assert anio == 2023
    por_provincia = precios.set_index("cpro")["precio_suelo_urbano_eur_m2"]
    assert por_provincia["04"] == pytest.approx(250.0)
    assert sorted(por_provincia.index) == ["01", "04"]  # La Rioja y los agregados se descartan


def test_suelo_falla_si_no_hay_ningun_anio_completo():
    filas = _filas_xls()
    filas[socioeconomia.FILA_TRIMESTRES][4:6] = ["", ""]

    with pytest.raises(ValueError, match="año completo"):
        socioeconomia.precios_suelo_xls(filas)


def test_todos_los_codigos_de_provincia_de_mivau_son_validos():
    codigos = list(socioeconomia.PROVINCIAS_MIVAU.values())

    assert len(codigos) == len(set(codigos)) == 50
    assert all(len(c) == 2 and c.isdigit() for c in codigos)


def test_provincias_sin_dato_toman_el_precio_de_la_mas_cercana():
    municipios = pd.DataFrame(
        {
            "cpro": ["11", "11", "21", "51"],
            "provincia": ["Cádiz", "Cádiz", "Huelva", "Ceuta"],
            "lat": [36.5, 36.7, 37.3, 35.89],
            "lon": [-6.2, -6.0, -6.9, -5.32],
        }
    )
    precios = pd.DataFrame({"cpro": ["11", "21"], "precio_suelo_urbano_eur_m2": [100.0, 50.0]})

    tabla = socioeconomia.precio_suelo_por_provincia(precios, municipios).set_index("cpro")

    assert tabla.loc["51", "precio_suelo_urbano_eur_m2"] == 100.0  # Ceuta está más cerca de Cádiz
    assert tabla.loc["51", "precio_suelo_imputado"]
    assert not tabla.loc["11", "precio_suelo_imputado"]
    assert list(tabla.reset_index().columns) == socioeconomia.COLUMNAS_SUELO_PROVINCIA


def test_normalizar_nombre_quita_tildes_y_espacios():
    assert socioeconomia.normalizar_nombre("Ávila    ") == "avila"
    assert socioeconomia.normalizar_nombre("Coruña (A)") == "coruna (a)"


def test_descargar_suelo_usa_el_respaldo_si_la_url_oficial_falla(tmp_path, monkeypatch):
    import requests

    monkeypatch.setattr(socioeconomia.config, "RAW_DIR", tmp_path)
    pedidas = []

    def descargar_falso(url, destino, *, forzar=False):
        pedidas.append(url)
        if url == socioeconomia.URL_SUELO_OFICIAL:
            raise requests.ConnectionError("503")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"xls")
        return destino

    monkeypatch.setattr(socioeconomia, "descargar_fichero", descargar_falso)

    destino = socioeconomia.descargar_suelo()
    socioeconomia.descargar_suelo()  # idempotente

    assert pedidas == [socioeconomia.URL_SUELO_OFICIAL, socioeconomia.URL_SUELO_RESPALDO]
    assert destino.exists()
    assert (destino.parent / "_meta.json").exists()
