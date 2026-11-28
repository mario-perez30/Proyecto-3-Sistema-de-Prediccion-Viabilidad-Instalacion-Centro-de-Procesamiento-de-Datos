import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import responses

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import agua

CONFIG = cargar_yaml("fuentes/agua")


def _csv_aqueduct(filas: list[dict[str, str]], columnas: list[str]) -> bytes:
    """Genera un CSV con la cabecera de Aqueduct (columnas configuradas + gid_0)."""
    cabecera = [*columnas, "gid_0"]
    lineas = [",".join(cabecera)]
    for fila in filas:
        lineas.append(",".join(fila.get(campo, "") for campo in cabecera))
    return ("\n".join(lineas) + "\n").encode("utf-8")


def _zip_aqueduct(csv_bytes: bytes, miembro: str) -> bytes:
    """Empaqueta el CSV en un ZIP en memoria con el nombre de miembro configurado."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archivo:
        archivo.writestr(miembro, csv_bytes)
    return buffer.getvalue()


FILAS_PRUEBA = [
    {
        "aqid": "1733",
        "gid_0": "ESP",
        "gid_1": "ESP.14_1",
        "name_1": "Islas Canarias",
        "bws_raw": "0.3262984074461497",
        "bws_label": "Medium - High (20-40%)",
        "bws_score": "2.7",
    },
    {
        "aqid": "0042",
        "gid_0": "ESP",
        "gid_1": "ESP.2_1",
        "name_1": "Aragón",
        "bws_raw": "-9999.0",
        "bws_label": "No Data",
        "bws_score": "-9999.0",
    },
    {
        "aqid": "9999",
        "gid_0": "FRA",
        "gid_1": "FRA.1_1",
        "name_1": "Otra",
        "bws_raw": "0.9",
        "bws_label": "Extremely High",
        "bws_score": "4.0",
    },
]


@pytest.fixture
def mock_http() -> Any:
    with responses.RequestsMock() as simulador:
        yield simulador


def test_extrae_solo_filas_de_espana_y_conserva_codigos_como_texto(tmp_path: Path) -> None:
    # Arrange
    ruta_zip = tmp_path / "aqueduct.zip"
    ruta_zip.write_bytes(
        _zip_aqueduct(_csv_aqueduct(FILAS_PRUEBA, CONFIG["columnas"]), CONFIG["miembro_csv"])
    )

    # Act
    tabla = agua.leer_subcuencas_pais(ruta_zip, CONFIG)

    # Assert
    assert list(tabla.columns) == CONFIG["columnas"]
    assert len(tabla) == 2
    assert tabla["aqid"].tolist() == ["1733", "0042"]
    assert tabla["bws_raw"].tolist()[1] == "-9999.0"


def test_lanza_error_si_falta_una_columna_configurada(tmp_path: Path) -> None:
    # Arrange
    columnas_sin_bws = [c for c in CONFIG["columnas"] if c != "bws_raw"]
    ruta_zip = tmp_path / "aqueduct.zip"
    ruta_zip.write_bytes(
        _zip_aqueduct(_csv_aqueduct(FILAS_PRUEBA, columnas_sin_bws), CONFIG["miembro_csv"])
    )

    # Act / Assert
    with pytest.raises(ValueError, match="bws_raw"):
        agua.leer_subcuencas_pais(ruta_zip, CONFIG)


def test_descargar_escribe_tabla_parquet_y_meta(tmp_path: Path, mock_http: Any) -> None:
    # Arrange
    zip_bytes = _zip_aqueduct(
        _csv_aqueduct(FILAS_PRUEBA, CONFIG["columnas"]), CONFIG["miembro_csv"]
    )
    mock_http.add(responses.GET, CONFIG["url"], body=zip_bytes, status=200)

    # Act
    tabla_path = agua.descargar(carpeta=tmp_path)

    # Assert
    assert tabla_path == tmp_path / CONFIG["nombre_tabla"]
    assert len(pd.read_parquet(tabla_path)) == 2
    meta = json.loads((tmp_path / "_meta.json").read_text(encoding="utf-8"))
    assert meta["fuente"] == CONFIG["fuente"]
    assert meta["url"] == CONFIG["url"]
    assert meta["licencia"] == CONFIG["licencia"]
    assert meta["filas"] == 2


def test_descargar_no_repite_la_peticion_si_la_tabla_ya_existe(
    tmp_path: Path, mock_http: Any
) -> None:
    # Arrange
    zip_bytes = _zip_aqueduct(
        _csv_aqueduct(FILAS_PRUEBA, CONFIG["columnas"]), CONFIG["miembro_csv"]
    )
    mock_http.add(responses.GET, CONFIG["url"], body=zip_bytes, status=200)
    agua.descargar(carpeta=tmp_path)

    # Act
    agua.descargar(carpeta=tmp_path)

    # Assert
    assert len(mock_http.calls) == 1


def test_demarcacion_por_provincia_cubre_las_52_provincias() -> None:
    # Arrange / Act
    mapa = agua.demarcacion_por_provincia()

    # Assert
    assert len(mapa) == 52
    assert mapa["28"] == "Tajo"
    assert mapa["52"] == "Melilla"


def test_demarcacion_por_provincia_falla_si_una_provincia_no_tiene_demarcacion() -> None:
    # Arrange
    provincias = {codigo: dict(datos) for codigo, datos in CONFIG["provincias_demarcacion"].items()}
    provincias["01"]["demarcacion"] = ""
    config_erronea = {"provincias_demarcacion": provincias}

    # Act / Assert
    with pytest.raises(ValueError, match="01"):
        agua.demarcacion_por_provincia(config_erronea)
