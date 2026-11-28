"""Tests de la ingesta de cobertura de banda ancha con un XLSX sintético (sin red)."""

from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import responses

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import cobertura

CABECERAS = [
    "Comunidad Autónoma",
    "Provincia",
    "CMUN",
    "Municipio",
    "FTTH \n(junio 2024)",
    "FTTH \n(junio 2025)",
    "HFC\n(junio 2025)",
    "Cob. 100Mbps condiciones máxima demanda\n(junio 2024)",
    "Cob. 100Mbps condiciones máxima demanda\n(junio 2025)",
    "Cob. 1Gbps descarga condiciones máxima demanda\n(junio 2024)",
    "Cob. 1Gbps descarga condiciones máxima demanda\n(junio 2025)",
    "5G\n(junio 2025)",
]
FILAS = [
    [
        "País Vasco",
        "Araba/Álava",
        "01001",
        "Alegría-Dulantzi",
        0.9,
        0.95,
        0,
        0.8,
        0.85,
        0.5,
        0.6,
        1,
    ],
    ["Madrid", "Madrid", "28079", "Madrid", 0.99, 1.0, 0, 0.98, 0.99, 0.9, 0.95, 1],
]


@pytest.fixture
def config() -> dict[str, Any]:
    """Configuración real de la fuente."""
    return cargar_yaml(cobertura.CONFIG_FUENTE)


@pytest.fixture
def bronze_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirige `data/bronze` a una carpeta temporal para no tocar los datos reales."""
    monkeypatch.setattr(rutas, "BRONZE", tmp_path / "bronze")
    return tmp_path / "bronze"


@pytest.fixture
def xlsx_bytes(tmp_path: Path, config: dict[str, Any]) -> bytes:
    """Genera un XLSX mínimo con la hoja municipal y el código INE como texto."""
    ruta = tmp_path / "origen.xlsx"
    tabla = pd.DataFrame(FILAS, columns=CABECERAS)
    with pd.ExcelWriter(ruta) as escritor:
        tabla.to_excel(escritor, sheet_name=config["hoja_municipios"], index=False)
    return ruta.read_bytes()


def test_tabla_larga_tiene_una_fila_por_municipio_y_anio(config: dict[str, Any]) -> None:
    # Arrange
    hoja = pd.DataFrame(FILAS, columns=CABECERAS)

    # Act
    tabla = cobertura.tabla_larga(hoja, config)

    # Assert
    assert list(tabla.columns) == ["cod_ine", "anio", "pct_ftth", "pct_100mbps", "pct_1gbps"]
    assert len(tabla) == 4
    assert sorted(tabla["anio"].unique()) == [2024, 2025]
    fila = tabla[(tabla["cod_ine"] == "28079") & (tabla["anio"] == 2025)].iloc[0]
    assert fila["pct_ftth"] == pytest.approx(1.0)
    assert fila["pct_100mbps"] == pytest.approx(0.99)
    assert fila["pct_1gbps"] == pytest.approx(0.95)


def test_tabla_larga_repone_ceros_a_la_izquierda_del_codigo(config: dict[str, Any]) -> None:
    # Arrange
    hoja = pd.DataFrame(FILAS, columns=CABECERAS)
    hoja["CMUN"] = ["1001", "28079"]

    # Act
    tabla = cobertura.tabla_larga(hoja, config)

    # Assert
    assert "01001" in set(tabla["cod_ine"])


def test_tabla_larga_falla_sin_columna_de_codigo(config: dict[str, Any]) -> None:
    # Arrange
    hoja = pd.DataFrame(FILAS, columns=CABECERAS).drop(columns=["CMUN"])

    # Act / Assert
    with pytest.raises(ValueError, match="CMUN"):
        cobertura.tabla_larga(hoja, config)


def test_tabla_larga_falla_si_falta_un_indicador(config: dict[str, Any]) -> None:
    # Arrange
    hoja = pd.DataFrame(FILAS, columns=CABECERAS)
    hoja = hoja.drop(columns=[c for c in CABECERAS if c.startswith("Cob. 1Gbps")])

    # Act / Assert
    with pytest.raises(ValueError, match="Faltan indicadores"):
        cobertura.tabla_larga(hoja, config)


@responses.activate
def test_descargar_guarda_xlsx_parquet_y_meta(
    bronze_temporal: Path, config: dict[str, Any], xlsx_bytes: bytes
) -> None:
    # Arrange
    responses.get(config["url_xlsx"], body=xlsx_bytes)

    # Act
    carpeta = cobertura.descargar()

    # Assert
    assert carpeta == bronze_temporal / "cobertura"
    assert (carpeta / config["ficheros"]["xlsx"]).is_file()
    tabla = pd.read_parquet(carpeta / config["ficheros"]["tabla"])
    assert len(tabla) == 4
    assert set(tabla["cod_ine"]) == {"01001", "28079"}
    assert (carpeta / "_meta.json").is_file()


@responses.activate
def test_descargar_no_repite_peticiones_si_ya_existe_bronze(
    bronze_temporal: Path, config: dict[str, Any], xlsx_bytes: bytes
) -> None:
    # Arrange
    responses.get(config["url_xlsx"], body=xlsx_bytes)
    cobertura.descargar()
    llamadas_previas = len(responses.calls)

    # Act
    cobertura.descargar()

    # Assert
    assert len(responses.calls) == llamadas_previas


@responses.activate
def test_descargar_con_forzar_vuelve_a_pedir_el_fichero(
    bronze_temporal: Path, config: dict[str, Any], xlsx_bytes: bytes
) -> None:
    # Arrange
    responses.get(config["url_xlsx"], body=xlsx_bytes)
    cobertura.descargar()
    llamadas_previas = len(responses.calls)

    # Act
    cobertura.descargar(forzar=True)

    # Assert
    assert len(responses.calls) > llamadas_previas
