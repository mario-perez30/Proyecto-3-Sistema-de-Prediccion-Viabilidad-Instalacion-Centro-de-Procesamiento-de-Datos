import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import requests
import responses

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import mdt
from p3_planificacion_cpd.ingesta.mdt import Tesela

URL_BASE = "https://copernicus-dem-90m.s3.amazonaws.com"
PLANTILLA = "Copernicus_DSM_COG_30_{celda}_DEM"
URL_MADRID = (
    f"{URL_BASE}/Copernicus_DSM_COG_30_N40_00_W004_00_DEM/"
    "Copernicus_DSM_COG_30_N40_00_W004_00_DEM.tif"
)
COBERTURA_PEQUENA = {
    "latitud_min": 40,
    "latitud_max": 42,
    "longitud_min": -4,
    "longitud_max": -2,
}
PARALELISMO_TESTS = 2


@pytest.fixture
def mock_http() -> Iterator[responses.RequestsMock]:
    with responses.RequestsMock() as simulador:
        yield simulador


def test_celda_usa_hemisferio_norte_y_oeste_con_ceros_a_la_izquierda():
    # Arrange
    tesela = Tesela(latitud_sur=40, longitud_oeste=-4)

    # Act
    celda = tesela.celda

    # Assert
    assert celda == "N40_00_W004_00"


def test_celda_usa_hemisferio_sur_y_este_cuando_las_coordenadas_son_negativas_o_nulas():
    # Arrange
    tesela = Tesela(latitud_sur=-1, longitud_oeste=0)

    # Act
    celda = tesela.celda

    # Assert
    assert celda == "S01_00_E000_00"


def test_teselas_de_cobertura_incluye_el_limite_inferior_y_excluye_el_superior():
    # Arrange / Act
    teselas = mdt.teselas_de_cobertura(COBERTURA_PEQUENA)

    # Assert
    assert len(teselas) == 4
    assert Tesela(40, -4) in teselas
    assert Tesela(41, -3) in teselas
    assert all(tesela.latitud_sur < 42 for tesela in teselas)


def test_url_de_tesela_sigue_la_estructura_del_bucket():
    # Arrange
    clave = mdt.clave_tesela(PLANTILLA, Tesela(40, -4))

    # Act
    url = mdt.url_tesela(URL_BASE, clave)

    # Assert
    assert url == URL_MADRID


def test_descarga_las_teselas_existentes_y_marca_como_no_disponibles_las_404(
    mock_http: responses.RequestsMock, tmp_path: Path
):
    # Arrange
    teselas = [Tesela(40, -4), Tesela(41, -4)]
    mock_http.add(responses.GET, URL_MADRID, body=b"tif madrid")
    mock_http.add(
        responses.GET,
        f"{URL_BASE}/Copernicus_DSM_COG_30_N41_00_W004_00_DEM/"
        "Copernicus_DSM_COG_30_N41_00_W004_00_DEM.tif",
        status=404,
    )

    # Act
    registros = mdt._descargar_teselas(
        teselas,
        carpeta=tmp_path,
        url_base=URL_BASE,
        plantilla_clave=PLANTILLA,
        paralelismo=PARALELISMO_TESTS,
        forzar=False,
    )

    # Assert
    disponibilidad = {registro["celda"]: registro["disponible"] for registro in registros}
    assert disponibilidad == {"N40_00_W004_00": True, "N41_00_W004_00": False}
    assert (tmp_path / "Copernicus_DSM_COG_30_N40_00_W004_00_DEM.tif").read_bytes() == (
        b"tif madrid"
    )
    assert not (tmp_path / "Copernicus_DSM_COG_30_N41_00_W004_00_DEM.tif").exists()


def test_no_vuelve_a_pedir_teselas_ya_descargadas(
    mock_http: responses.RequestsMock, tmp_path: Path
):
    # Arrange: sin respuestas registradas, cualquier petición fallaría
    (tmp_path / "Copernicus_DSM_COG_30_N40_00_W004_00_DEM.tif").write_bytes(b"ya")

    # Act
    registros = mdt._descargar_teselas(
        [Tesela(40, -4)],
        carpeta=tmp_path,
        url_base=URL_BASE,
        plantilla_clave=PLANTILLA,
        paralelismo=PARALELISMO_TESTS,
        forzar=False,
    )

    # Assert
    assert len(mock_http.calls) == 0
    assert registros[0]["disponible"] is True


def test_propaga_los_errores_distintos_de_404(mock_http: responses.RequestsMock, tmp_path: Path):
    # Arrange: un 403 no es un hueco del bucket, así que no debe ocultarse
    mock_http.add(responses.GET, URL_MADRID, status=403)

    # Act / Assert
    with pytest.raises(requests.HTTPError):
        mdt._descargar_teselas(
            [Tesela(40, -4)],
            carpeta=tmp_path,
            url_base=URL_BASE,
            plantilla_clave=PLANTILLA,
            paralelismo=1,
            forzar=False,
        )


def test_descargar_no_hace_peticiones_si_el_indice_ya_existe(
    mock_http: responses.RequestsMock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    # Arrange
    monkeypatch.setattr(mdt, "CARPETA_FUENTE", tmp_path)
    pd.DataFrame({"celda": ["N40_00_W004_00"], "disponible": [True]}).to_parquet(
        tmp_path / mdt.NOMBRE_INDICE, index=False
    )

    # Act
    carpeta = mdt.descargar()

    # Assert
    assert carpeta == tmp_path
    assert len(mock_http.calls) == 0


def test_descargar_escribe_indice_y_meta_con_el_numero_de_teselas_disponibles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    # Arrange: el reparto de teselas se simula; la red se prueba aparte
    monkeypatch.setattr(mdt, "CARPETA_FUENTE", tmp_path)

    def descargar_simulado(teselas: list[Tesela], **_: Any) -> list[dict[str, Any]]:
        return [
            {
                "celda": tesela.celda,
                "latitud_sur": tesela.latitud_sur,
                "longitud_oeste": tesela.longitud_oeste,
                "url": "https://example.org/x.tif",
                "disponible": tesela.latitud_sur == 40,
            }
            for tesela in teselas
        ]

    monkeypatch.setattr(mdt, "_descargar_teselas", descargar_simulado)

    # Act
    mdt.descargar()

    # Assert
    indice = pd.read_parquet(tmp_path / mdt.NOMBRE_INDICE)
    assert len(indice) > 1
    assert indice["disponible"].sum() < len(indice)
    meta = json.loads((tmp_path / "_meta.json").read_text(encoding="utf-8"))
    assert meta["fuente"] == "mdt"
    assert meta["filas"] == int(indice["disponible"].sum())
    assert "Copernicus" in meta["licencia"]


def test_configuracion_de_mdt_define_cobertura_y_plantilla():
    # Arrange / Act
    parametros = cargar_yaml("fuentes/mdt")

    # Assert
    assert parametros["cobertura"]["latitud_min"] == 27
    assert parametros["cobertura"]["longitud_max"] == 5
    assert "{celda}" in parametros["plantilla_clave"]
    assert parametros["paralelismo"] <= 4


@pytest.mark.red
def test_tesela_de_madrid_existe_en_el_bucket_de_copernicus():
    # Arrange / Act
    respuesta = requests.head(URL_MADRID, timeout=60)

    # Assert
    assert respuesta.status_code == 200
