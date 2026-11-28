import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import responses

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import ine
from p3_planificacion_cpd.ingesta.http import NOMBRE_META

ANIO_ULTIMO = 2025
ANIO_BASE = 2015
VARIABLE_MUNICIPIO = 19
VARIABLE_SEXO = 18
VARIABLE_CCAA = 70
VARIABLE_NIVEL = 137
VARIABLE_ESTADISTICO = 647
VARIABLE_PAIS = 349
VARIABLE_CONCEPTO = 1117
CODIGO_TOTAL_SEXO = "0"
Metadato = tuple[int, str, str]


@pytest.fixture
def bronze_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirige `data/bronze` a una carpeta temporal para no tocar los datos reales."""
    monkeypatch.setattr(rutas, "BRONZE", tmp_path)
    return tmp_path


@pytest.fixture
def cfg() -> dict[str, Any]:
    return cargar_yaml(ine.NOMBRE_CONFIG)


def _serie(metadatos: list[Metadato], anio: int, valor: float | None, secreto: bool = False):
    """Serie de la API del INE con sus metadatos (variable, nombre, código) y una observación."""
    return {
        "COD": "SERIE",
        "Nombre": ". ".join(nombre for _, nombre, _ in metadatos),
        "FK_Unidad": 3,
        "FK_Escala": 1,
        "MetaData": [
            {"Id": 0, "FK_Variable": variable, "Nombre": nombre, "Codigo": codigo}
            for variable, nombre, codigo in metadatos
        ],
        "Data": [
            {
                "Fecha": 0,
                "FK_TipoDato": 1,
                "FK_Periodo": 28,
                "Anyo": anio,
                "Valor": valor,
                "Secreto": secreto,
            }
        ],
    }


def _poblacion(anio: int, municipios: list[tuple[str, str]]) -> list[dict[str, Any]]:
    """Series de población: total, hombres y mujeres por cada municipio (código, nombre)."""
    series = []
    for codigo, nombre in municipios:
        municipio = (VARIABLE_MUNICIPIO, nombre, codigo)
        for sexo, codigo_sexo, valor in [
            ("Total", "0", 100),
            ("Hombres", "1", 60),
            ("Mujeres", "2", 40),
        ]:
            metadatos = [municipio, (VARIABLE_SEXO, sexo, codigo_sexo)]
            series.append(_serie(metadatos, anio, valor))
    return series


def _ccaa(variable_extra: Metadato, codigo: str, nombre: str) -> list[Metadato]:
    return [(VARIABLE_CCAA, nombre, codigo), variable_extra]


def _respuesta(series: list[dict[str, Any]]) -> str:
    return json.dumps(series)


def _registrar_tabla(
    simulador: responses.RequestsMock, tabla: int, consulta: str, series: list[dict[str, Any]]
) -> None:
    """Registra la respuesta simulada de una tabla para una consulta concreta (nult o date)."""
    patron = re.compile(rf".*DATOS_TABLA/{tabla}\?{re.escape(consulta)}.*")
    simulador.add(responses.GET, patron, body=_respuesta(series), content_type="application/json")


@pytest.fixture
def mock_ine(bronze_temporal: Path):
    with responses.RequestsMock(assert_all_requests_are_fired=False) as simulador:
        _registrar_tabla(
            simulador,
            29005,
            "nult=1",
            _poblacion(ANIO_ULTIMO, [("02001", "Abengibre"), ("28079", "Madrid")]),
        )
        _registrar_tabla(
            simulador,
            29005,
            f"date={ANIO_BASE}0101:{ANIO_BASE}0101",
            _poblacion(ANIO_BASE, [("02001", "Abengibre"), ("28079", "Madrid")]),
        )
        _registrar_tabla(
            simulador,
            28191,
            "nult=1",
            [
                _serie(
                    [
                        (VARIABLE_CCAA, "Andalucía", "01"),
                        (VARIABLE_SEXO, "Ambos sexos", ""),
                        (VARIABLE_ESTADISTICO, "Media", ""),
                    ],
                    2024,
                    25000.5,
                ),
                _serie(
                    [
                        (VARIABLE_CCAA, "Madrid, Comunidad de", "13"),
                        (VARIABLE_SEXO, "Ambos sexos", ""),
                        (VARIABLE_ESTADISTICO, "Media", ""),
                    ],
                    2024,
                    31000.0,
                ),
                _serie(
                    [
                        (VARIABLE_CCAA, "Madrid, Comunidad de", "13"),
                        (VARIABLE_SEXO, "Ambos sexos", ""),
                        (VARIABLE_ESTADISTICO, "Percentil 10", ""),
                    ],
                    2024,
                    15000.0,
                ),
                _serie(
                    [
                        (VARIABLE_PAIS, "Total Nacional", "00"),
                        (VARIABLE_SEXO, "Ambos sexos", ""),
                        (VARIABLE_ESTADISTICO, "Media", ""),
                    ],
                    2024,
                    29540.26,
                ),
            ],
        )
        _registrar_tabla(
            simulador,
            74959,
            "nult=1",
            [
                _serie(
                    [(VARIABLE_CONCEPTO, "Coste unitario por agua suministrada", "")], 2024, 1.09
                ),
                _serie(
                    [(VARIABLE_CONCEPTO, "Coste unitario por alcantarillado y depuración", "")],
                    2024,
                    0.93,
                ),
            ],
        )
        _registrar_tabla(
            simulador,
            66018,
            "nult=1",
            [
                _serie(
                    [
                        (VARIABLE_CCAA, "Andalucía", "01"),
                        (VARIABLE_SEXO, "Ambos sexos", ""),
                        (VARIABLE_NIVEL, "Educación superior", "C"),
                    ],
                    2025,
                    30.2,
                ),
                _serie(
                    [
                        (VARIABLE_CCAA, "Andalucía", "01"),
                        (VARIABLE_SEXO, "Ambos sexos", ""),
                        (VARIABLE_NIVEL, "Analfabetos", "01"),
                    ],
                    2025,
                    0.5,
                ),
                _serie(
                    [
                        (VARIABLE_CCAA, "Madrid, Comunidad de", "13"),
                        (VARIABLE_SEXO, "Hombres", "1"),
                        (VARIABLE_NIVEL, "Educación superior", "C"),
                    ],
                    2025,
                    45.0,
                ),
            ],
        )
        yield simulador


def test_descargar_genera_los_cuatro_indicadores_con_su_meta(mock_ine, bronze_temporal: Path):
    # Arrange / Act
    carpeta = ine.descargar()

    # Assert
    assert carpeta == bronze_temporal / "ine"
    for indicador in [ine.POBLACION, ine.SALARIO, ine.AGUA, ine.EDUCACION]:
        assert (carpeta / indicador / f"{indicador}.parquet").is_file()
        assert (carpeta / indicador / NOMBRE_META).is_file()


def test_poblacion_usa_el_ultimo_anio_y_el_de_hace_diez_con_codigos_de_cinco_digitos(
    mock_ine, bronze_temporal: Path
):
    # Arrange / Act
    ine.descargar()

    # Assert
    poblacion = pd.read_parquet(bronze_temporal / "ine" / ine.POBLACION / "poblacion.parquet")
    assert set(poblacion["anio"]) == {ANIO_BASE, ANIO_ULTIMO}
    assert set(poblacion["cod_ine"]) == {"02001", "28079"}
    assert poblacion["cod_ine"].str.len().eq(5).all()
    assert len(poblacion) == 4
    assert set(poblacion.columns) == set(ine.COLUMNAS_POBLACION)


def test_poblacion_solo_conserva_el_total_de_habitantes(mock_ine, bronze_temporal: Path):
    # Arrange / Act
    ine.descargar()

    # Assert
    poblacion = pd.read_parquet(bronze_temporal / "ine" / ine.POBLACION / "poblacion.parquet")
    assert set(poblacion["poblacion"]) == {100}


def test_salario_conserva_solo_ambos_sexos_media_por_comunidad(mock_ine, bronze_temporal: Path):
    # Arrange / Act
    ine.descargar()

    # Assert
    salario = pd.read_parquet(bronze_temporal / "ine" / ine.SALARIO / "salario.parquet")
    assert list(salario["cod_ccaa"]) == ["01", "13"]
    assert list(salario["salario_medio_anual_eur"]) == [25000.5, 31000.0]
    assert set(salario["anio"]) == {2024}


def test_agua_conserva_solo_el_coste_del_suministro_a_nivel_nacional(
    mock_ine, bronze_temporal: Path
):
    # Arrange / Act
    ine.descargar()

    # Assert
    agua = pd.read_parquet(bronze_temporal / "ine" / ine.AGUA / "agua.parquet")
    assert list(agua["eur_m3"]) == [1.09]
    assert list(agua["ambito"]) == [ine.AMBITO_NACIONAL]


def test_educacion_conserva_solo_educacion_superior_por_comunidad(mock_ine, bronze_temporal: Path):
    # Arrange / Act
    ine.descargar()

    # Assert
    educacion = pd.read_parquet(bronze_temporal / "ine" / ine.EDUCACION / "educacion.parquet")
    assert list(educacion["cod_ccaa"]) == ["01"]
    assert list(educacion["nivel"]) == ["educacion_superior"]
    assert list(educacion["pct_poblacion_16_mas"]) == [30.2]


def test_descargar_no_repite_peticiones_si_los_json_ya_existen(mock_ine, bronze_temporal: Path):
    # Arrange
    ine.descargar()
    peticiones_iniciales = len(mock_ine.calls)

    # Act
    ine.descargar()

    # Assert
    assert peticiones_iniciales == 5
    assert len(mock_ine.calls) == peticiones_iniciales


def test_meta_registra_fuente_licencia_url_y_filas(mock_ine, bronze_temporal: Path, cfg):
    # Arrange / Act
    ine.descargar()

    # Assert
    meta = json.loads((bronze_temporal / "ine" / ine.POBLACION / NOMBRE_META).read_text("utf-8"))
    assert meta["fuente"] == cfg["fuente"]
    assert meta["licencia"] == cfg["licencia"]
    assert meta["filas"] == 4
    assert "nult=1" in meta["url"]
    assert "2015" in meta["descripcion"] and "2025" in meta["descripcion"]


def test_tabla_poblacion_ignora_series_sin_municipio(cfg: dict[str, Any]):
    # Arrange
    series = [_serie([(VARIABLE_SEXO, "Total", "0")], ANIO_ULTIMO, 10)]

    # Act
    tabla = ine._tabla_poblacion(series, cfg[ine.POBLACION])

    # Assert
    assert tabla.empty
    assert list(tabla.columns) == ine.COLUMNAS_POBLACION


def test_tabla_poblacion_rechaza_un_codigo_de_municipio_que_no_tiene_cinco_digitos(
    cfg: dict[str, Any],
):
    # Arrange
    series = _poblacion(ANIO_ULTIMO, [("2001", "Abengibre")])

    # Act / Assert
    with pytest.raises(ValueError, match="Código de municipio"):
        ine._tabla_poblacion(series, cfg[ine.POBLACION])


def test_tabla_salario_omite_los_valores_secretos(cfg: dict[str, Any]):
    # Arrange
    metadatos = [
        (VARIABLE_CCAA, "Andalucía", "01"),
        (VARIABLE_SEXO, "Ambos sexos", ""),
        (VARIABLE_ESTADISTICO, "Media", ""),
    ]
    series = [_serie(metadatos, ANIO_ULTIMO, None, secreto=True)]

    # Act
    tabla = ine._tabla_salario(series, cfg[ine.SALARIO])

    # Assert
    assert tabla.empty


def test_leer_series_falla_si_la_api_devuelve_un_mensaje_en_lugar_de_datos(tmp_path: Path):
    # Arrange
    ruta = tmp_path / "tabla.json"
    ruta.write_text(json.dumps({"status": "No existen series para la tabla"}), encoding="utf-8")

    # Act / Assert
    with pytest.raises(ValueError, match="No existen series"):
        ine._leer_series(ruta)


def test_url_tabla_compone_la_consulta_con_metadatos_de_codigos(cfg: dict[str, Any]):
    # Arrange / Act
    url = ine._url_tabla(cfg, 29005, "nult=1")

    # Assert
    assert url == f"{cfg['api_base']}/DATOS_TABLA/29005?nult=1&tip=M"


@pytest.mark.red
def test_descarga_real_del_ine_cubre_municipios_comunidades_y_educacion():
    # Arrange / Act: usa la descarga real y la caché local de data/bronze
    ine.descargar()
    carpeta = rutas.BRONZE / ine.NOMBRE_CARPETA

    # Assert
    poblacion = pd.read_parquet(carpeta / ine.POBLACION / "poblacion.parquet")
    assert poblacion[poblacion["anio"] == poblacion["anio"].max()]["cod_ine"].nunique() > 8000
    salario = pd.read_parquet(carpeta / ine.SALARIO / "salario.parquet")
    assert salario["cod_ccaa"].nunique() == 17
    educacion = pd.read_parquet(carpeta / ine.EDUCACION / "educacion.parquet")
    assert educacion["cod_ccaa"].nunique() >= 17
