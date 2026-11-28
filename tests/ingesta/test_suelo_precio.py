from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import responses

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import suelo_precio
from p3_planificacion_cpd.ingesta.http import NOMBRE_META

NUM_PROVINCIAS = 50
ANCHO_HOJA = 11


@pytest.fixture
def bronze_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(rutas, "BRONZE", tmp_path)
    return tmp_path


@pytest.fixture
def cfg() -> dict[str, Any]:
    return cargar_yaml(suelo_precio.NOMBRE_CONFIG)


def _filas_xls(cfg: dict[str, Any]) -> list[list[Any]]:
    """Hoja mínima con la distribución real: 2023 completo y 2024 con un solo trimestre."""
    filas: list[list[Any]] = [[""] * ANCHO_HOJA for _ in range(cfg["primera_fila_datos"])]
    # columnas 2-5: 2023 (4 trimestres); columnas 6-9: 2024 (solo el primero publicado)
    filas[cfg["fila_anios"]][2] = "Año 2023"
    filas[cfg["fila_anios"]][6] = "Año 2024"
    for columna, etiqueta in zip(range(2, 7), ["1º", "2º", "3º", "4º", "1º"], strict=True):
        filas[cfg["fila_trimestres"]][columna] = etiqueta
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


def test_usa_el_ultimo_anio_completo_y_la_media_de_sus_trimestres(cfg):
    df = suelo_precio.tabla_precios(_filas_xls(cfg), cfg)

    almeria = df[df["cod_territorial"] == "04"].iloc[0]
    assert almeria["eur_m2"] == pytest.approx(250.0)
    assert almeria["anio"] == 2023


def test_descarta_cabeceras_de_comunidad_total_y_provincias_con_pocos_trimestres(cfg):
    df = suelo_precio.tabla_precios(_filas_xls(cfg), cfg)

    assert sorted(df["cod_territorial"]) == ["01", "04"]


def test_columnas_y_valores_fijos_del_esquema(cfg):
    df = suelo_precio.tabla_precios(_filas_xls(cfg), cfg)

    assert list(df.columns) == suelo_precio.COLUMNAS
    assert set(df["nivel"]) == {"provincia"}
    assert set(df["tipo"]) == {"urbano"}
    assert set(df["operacion"]) == {"compra"}


def test_falla_si_no_hay_ningun_anio_completo(cfg):
    filas = _filas_xls(cfg)
    filas[cfg["fila_trimestres"]][4:6] = ["", ""]

    with pytest.raises(ValueError, match="año completo"):
        suelo_precio.tabla_precios(filas, cfg)


def test_normaliza_nombres_con_tildes_y_espacios():
    assert suelo_precio.normalizar_nombre("Ávila    ") == "avila"
    assert suelo_precio.normalizar_nombre("Coruña (A)") == "coruna (a)"


def test_todos_los_codigos_de_provincia_de_la_config_son_validos(cfg):
    codigos = list(cfg["provincias"].values())

    assert len(codigos) == len(set(codigos)) == NUM_PROVINCIAS
    assert all(len(c) == 2 and c.isdigit() for c in codigos)


@pytest.fixture
def lector_falso(monkeypatch: pytest.MonkeyPatch, cfg):
    monkeypatch.setattr(suelo_precio, "_leer_filas", lambda ruta, hoja: _filas_xls(cfg))


@responses.activate
def test_descargar_usa_la_url_oficial_y_escribe_bronze_y_meta(bronze_temporal, lector_falso, cfg):
    responses.get(cfg["url_oficial"], body=b"xls")

    carpeta = suelo_precio.descargar()

    assert (carpeta / cfg["nombre_fichero"]).read_bytes() == b"xls"
    assert len(pd.read_parquet(carpeta / cfg["nombre_parquet"])) == 2
    assert cfg["url_oficial"] in (carpeta / NOMBRE_META).read_text(encoding="utf-8")


@responses.activate
def test_descargar_recurre_al_respaldo_si_falla_la_oficial(bronze_temporal, lector_falso, cfg):
    responses.get(cfg["url_oficial"], status=503)
    responses.get(cfg["url_respaldo"], body=b"copia")

    carpeta = suelo_precio.descargar()

    assert (carpeta / cfg["nombre_fichero"]).read_bytes() == b"copia"
    assert cfg["url_respaldo"] in (carpeta / NOMBRE_META).read_text(encoding="utf-8")


@responses.activate
def test_descargar_es_idempotente(bronze_temporal, lector_falso, cfg):
    responses.get(cfg["url_oficial"], body=b"xls")
    suelo_precio.descargar()

    suelo_precio.descargar()

    assert len(responses.calls) == 1
