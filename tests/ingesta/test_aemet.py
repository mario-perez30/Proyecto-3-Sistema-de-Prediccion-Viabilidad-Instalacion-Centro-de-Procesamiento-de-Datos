import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
import responses

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import aemet

CONFIG = cargar_yaml("fuentes/aemet")
CLAVE_FALSA = "clave-de-prueba-0123456789"
HOY = date(2026, 11, 28)
ANIO_INI, ANIO_FIN = 2023, 2025
INDICATIVO = "0201E"
URL_INVENTARIO = CONFIG["url_base"] + CONFIG["endpoints"]["inventario"]
URL_DATOS_INVENTARIO = "https://datos.aemet.test/inventario"
URL_MENSUALES = CONFIG["url_base"] + CONFIG["endpoints"]["mensuales_anuales"].format(
    anio_ini=ANIO_INI, anio_fin=ANIO_FIN, indicativo=INDICATIVO
)
URL_DATOS_MENSUALES = "https://datos.aemet.test/mensuales"

INVENTARIO = [
    {
        "indicativo": INDICATIVO,
        "nombre": "ESTACION DE PRUEBA",
        "provincia": "ALBACETE",
        "latitud": "413512N",
        "longitud": "025309E",
        "altitud": "700",
    }
]
# Registros mensuales con el formato real de la API: mes sin cero inicial y mes 13 = total anual.
MENSUALES_PRUEBA = [
    {"fecha": "2023-1", "tm_mes": "5.0", "ta_max": "20.0(03/ene)", "nt_30": "0"},
    {"fecha": "2023-7", "tm_mes": "24,0", "ta_max": "38.5(14/jul)", "nt_30": "12"},
    {"fecha": "2023-13", "tm_mes": "14.0", "ta_max": "40.0(21/ago)", "nt_30": "99"},
]


def _mensuales(
    anio: int, meses: int, tm: str = "10.0", ta: str = "30.0(01/ago)"
) -> list[dict[str, str]]:
    """Registros mensuales sintéticos de `meses` meses de un año, con días ≥ 30 °C = 2 al mes."""
    return [
        {"fecha": f"{anio}-{mes}", "tm_mes": tm, "ta_max": ta, "nt_30": "2"}
        for mes in range(1, meses + 1)
    ]


@pytest.fixture
def mock_http() -> Iterator[Any]:
    with responses.RequestsMock() as simulador:
        yield simulador


@pytest.fixture
def pausas(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Registra las pausas entre peticiones en lugar de esperar de verdad."""
    registradas: list[float] = []
    monkeypatch.setattr(aemet.time, "sleep", registradas.append)
    return registradas


@pytest.fixture
def clave_en_entorno(monkeypatch: pytest.MonkeyPatch) -> str:
    """Define la clave de prueba sin leer el .env real."""
    monkeypatch.setattr(aemet, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setenv(CONFIG["variable_clave"], CLAVE_FALSA)
    return CLAVE_FALSA


def _respuesta_api(url_datos: str, estado: int = 200) -> dict[str, Any]:
    """Cuerpo JSON del primer paso de la API de AEMET."""
    return {"estado": estado, "descripcion": "exito", "datos": url_datos}


def test_parsea_coordenadas_en_formato_de_la_api() -> None:
    # Arrange / Act
    latitud = aemet.parsear_coordenada("413512N")
    longitud = aemet.parsear_coordenada("025309E")
    oeste = aemet.parsear_coordenada("0031200W")

    # Assert
    assert latitud == pytest.approx(41 + 35 / 60 + 12 / 3600)
    assert longitud == pytest.approx(2 + 53 / 60 + 9 / 3600)
    assert oeste == pytest.approx(-(3 + 12 / 60))


def test_rechaza_coordenada_con_formato_desconocido() -> None:
    # Arrange / Act / Assert
    with pytest.raises(ValueError, match="no reconocida"):
        aemet.parsear_coordenada("sin-coordenada")


def test_rango_de_tres_anios_cabe_en_una_peticion() -> None:
    # Arrange / Act
    inicio, fin = aemet.rango_anios(3, HOY, CONFIG["max_meses_por_peticion"])

    # Assert
    assert (inicio, fin) == (ANIO_INI, ANIO_FIN)


def test_rechaza_rango_de_cinco_anios_por_superar_el_limite_de_la_api() -> None:
    # Arrange / Act / Assert
    with pytest.raises(ValueError, match="36"):
        aemet.rango_anios(5, HOY, CONFIG["max_meses_por_peticion"])


def test_falla_con_error_claro_si_no_hay_clave(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.setattr(aemet, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv(CONFIG["variable_clave"], raising=False)

    # Act / Assert
    with pytest.raises(aemet.ClaveAemetError, match=CONFIG["variable_clave"]):
        aemet.obtener_clave(CONFIG["variable_clave"])


def test_devuelve_la_clave_del_entorno(clave_en_entorno: str) -> None:
    # Arrange / Act
    clave = aemet.obtener_clave(CONFIG["variable_clave"])

    # Assert
    assert clave == clave_en_entorno


def test_enmascara_la_clave_en_cualquier_texto() -> None:
    # Arrange
    mensaje = f"Error con la clave {CLAVE_FALSA} en la petición"

    # Act
    enmascarado = aemet.enmascarar(mensaje, CLAVE_FALSA)

    # Assert
    assert CLAVE_FALSA not in enmascarado
    assert "***" in enmascarado


def test_envia_la_clave_solo_en_la_primera_peticion_y_sigue_la_url_datos(
    mock_http: Any, pausas: list[float], clave_en_entorno: str
) -> None:
    # Arrange
    mock_http.add(responses.GET, URL_MENSUALES, json=_respuesta_api(URL_DATOS_MENSUALES))
    mock_http.add(responses.GET, URL_DATOS_MENSUALES, json=MENSUALES_PRUEBA)
    sesion = aemet.crear_sesion()

    # Act
    datos = aemet.obtener_datos(sesion, URL_MENSUALES, clave_en_entorno, CONFIG)

    # Assert
    assert datos == MENSUALES_PRUEBA
    primera, segunda = mock_http.calls[0].request, mock_http.calls[1].request
    assert primera.headers[CONFIG["cabecera_clave"]] == clave_en_entorno
    assert CONFIG["cabecera_clave"] not in segunda.headers
    assert pausas == [CONFIG["pausa_entre_peticiones_s"]] * 2


def test_error_de_clave_rechazada_no_revela_la_clave(
    mock_http: Any, pausas: list[float], clave_en_entorno: str
) -> None:
    # Arrange
    mock_http.add(responses.GET, URL_MENSUALES, status=401, json={"estado": 401})
    sesion = aemet.crear_sesion()

    # Act / Assert
    with pytest.raises(aemet.AemetApiError, match="401") as error:
        aemet.obtener_datos(sesion, URL_MENSUALES, clave_en_entorno, CONFIG)
    assert clave_en_entorno not in str(error.value)


def test_estacion_sin_datos_devuelve_lista_vacia(
    mock_http: Any, pausas: list[float], clave_en_entorno: str
) -> None:
    # Arrange
    mock_http.add(responses.GET, URL_MENSUALES, json={"estado": 404, "descripcion": "sin datos"})
    sesion = aemet.crear_sesion()

    # Act
    datos = aemet.obtener_datos(sesion, URL_MENSUALES, clave_en_entorno, CONFIG)

    # Assert
    assert datos == []


def test_resumen_anual_usa_solo_meses_y_ignora_el_total_anual() -> None:
    # Arrange
    campos = CONFIG["campos_mensuales"]

    # Act
    resumen = aemet.resumir_anios(INDICATIVO, MENSUALES_PRUEBA, campos)

    # Assert
    fila = resumen.iloc[0]
    assert len(resumen) == 1
    assert fila["anio"] == "2023"
    assert fila["tmed_anual_c"] == pytest.approx((5.0 + 24.0) / 2)
    assert fila["tmax_absoluta_c"] == pytest.approx(38.5)
    assert fila["dias_tmax_ge_30"] == 12
    assert fila["meses_con_datos"] == 2


def test_resumen_anual_ignora_formatos_de_fecha_que_no_son_meses() -> None:
    # Arrange
    registros = [{"fecha": "2023", "tm_mes": "99.0", "ta_max": "99.0", "nt_30": "9"}]

    # Act
    resumen = aemet.resumir_anios(INDICATIVO, registros, CONFIG["campos_mensuales"])

    # Assert
    assert resumen.empty


def test_no_vuelve_a_pedir_una_estacion_ya_descargada(
    tmp_path: Path, mock_http: Any, pausas: list[float], clave_en_entorno: str
) -> None:
    # Arrange
    ruta = aemet._ruta_estacion(tmp_path, CONFIG, INDICATIVO, ANIO_INI, ANIO_FIN)
    ruta.parent.mkdir(parents=True)
    ruta.write_text(json.dumps(MENSUALES_PRUEBA), encoding="utf-8")
    sesion = aemet.crear_sesion()

    # Act
    aemet.descargar_estacion(
        sesion, clave_en_entorno, CONFIG, INDICATIVO, tmp_path, ANIO_INI, ANIO_FIN, False
    )

    # Assert
    assert len(mock_http.calls) == 0


def test_descarta_indicativo_con_caracteres_no_validos(
    tmp_path: Path, mock_http: Any, pausas: list[float], clave_en_entorno: str
) -> None:
    # Arrange
    sesion = aemet.crear_sesion()

    # Act
    resultado = aemet.descargar_estacion(
        sesion, clave_en_entorno, CONFIG, "../otra", tmp_path, ANIO_INI, ANIO_FIN, False
    )

    # Assert
    assert resultado is None
    assert len(mock_http.calls) == 0


def test_resumen_por_estacion_solo_usa_anios_con_minimo_de_meses() -> None:
    # Arrange
    inventario = pd.DataFrame(
        [
            {
                "indicativo": INDICATIVO,
                "nombre": "X",
                "provincia": "Y",
                "latitud_dec": 40.0,
                "longitud_dec": -3.0,
                "altitud_m": 600.0,
            }
        ]
    )
    valores = pd.DataFrame(
        [
            {
                "indicativo": INDICATIVO,
                "anio": "2023",
                "tmed_anual_c": 10.0,
                "tmax_absoluta_c": 30.0,
                "dias_tmax_ge_30": 24.0,
                "meses_con_datos": 12,
            },
            {
                "indicativo": INDICATIVO,
                "anio": "2024",
                "tmed_anual_c": 20.0,
                "tmax_absoluta_c": 40.0,
                "dias_tmax_ge_30": 50.0,
                "meses_con_datos": 8,
            },
        ]
    )

    # Act
    tabla = aemet.resumir_estaciones(inventario, valores, CONFIG)

    # Assert
    fila = tabla.iloc[0]
    assert fila["anios_validos"] == 1
    assert fila["tm_anual_c"] == pytest.approx(10.0)
    assert fila["tmax_abs_c"] == pytest.approx(30.0)
    assert fila["dias_calor_anual"] == pytest.approx(24.0)
    assert fila["variable_calor"] == CONFIG["variable_calor"]


def test_estacion_sin_valores_queda_en_la_tabla_con_cero_anios_validos() -> None:
    # Arrange
    inventario = pd.DataFrame(
        [
            {
                "indicativo": INDICATIVO,
                "nombre": "X",
                "provincia": "Y",
                "latitud_dec": 40.0,
                "longitud_dec": -3.0,
                "altitud_m": 600.0,
            }
        ]
    )
    valores = pd.DataFrame(columns=aemet.COLUMNAS_ANUALES)

    # Act
    tabla = aemet.resumir_estaciones(inventario, valores, CONFIG)

    # Assert
    assert len(tabla) == 1
    assert tabla.loc[0, "anios_validos"] == 0
    assert np.isnan(tabla.loc[0, "tm_anual_c"])


def test_descarga_inventario_y_valores_y_es_reanudable(
    tmp_path: Path,
    mock_http: Any,
    pausas: list[float],
    clave_en_entorno: str,
) -> None:
    # Arrange
    mensuales = _mensuales(2023, 12) + _mensuales(2024, 12) + _mensuales(2025, 2)
    mock_http.add(responses.GET, URL_INVENTARIO, json=_respuesta_api(URL_DATOS_INVENTARIO))
    mock_http.add(responses.GET, URL_DATOS_INVENTARIO, json=INVENTARIO)
    mock_http.add(responses.GET, URL_MENSUALES, json=_respuesta_api(URL_DATOS_MENSUALES))
    mock_http.add(responses.GET, URL_DATOS_MENSUALES, json=mensuales)

    # Act
    ruta_clima = aemet.descargar(carpeta=tmp_path, hoy=HOY)
    peticiones_primera_vez = len(mock_http.calls)
    aemet.descargar(carpeta=tmp_path, hoy=HOY)

    # Assert
    clima = pd.read_parquet(ruta_clima)
    assert list(clima.columns) == aemet.COLUMNAS_CLIMA
    assert clima.loc[0, "lat"] == pytest.approx(41 + 35 / 60 + 12 / 3600)
    assert clima.loc[0, "anios_validos"] == 2
    assert clima.loc[0, "variable_dias_calor"] == CONFIG["variable_calor"]
    assert clima.loc[0, "temp_media_anual"] == pytest.approx(10.0)
    assert clima.loc[0, "temp_max_abs"] == pytest.approx(30.0)
    assert clima.loc[0, "dias_calor"] == pytest.approx(24.0)
    valores = pd.read_parquet(tmp_path / CONFIG["ficheros"]["valores_parquet"])
    assert sorted(valores["anio"]) == ["2023", "2024", "2025"]
    assert len(mock_http.calls) == peticiones_primera_vez
    meta = json.loads((tmp_path / "_meta.json").read_text(encoding="utf-8"))
    assert meta["filas"] == len(clima)
    assert meta["licencia"] == CONFIG["licencia"]


def test_no_hace_peticiones_si_falta_la_clave(
    tmp_path: Path, mock_http: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    monkeypatch.setattr(aemet, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv(CONFIG["variable_clave"], raising=False)

    # Act / Assert
    with pytest.raises(aemet.ClaveAemetError):
        aemet.descargar(carpeta=tmp_path, hoy=HOY)
    assert len(mock_http.calls) == 0


SEGUNDO_INDICATIVO = "0202X"
URL_MENSUALES_SEGUNDA = CONFIG["url_base"] + CONFIG["endpoints"]["mensuales_anuales"].format(
    anio_ini=ANIO_INI, anio_fin=ANIO_FIN, indicativo=SEGUNDO_INDICATIVO
)
INVENTARIO_DOS = INVENTARIO + [{**INVENTARIO[0], "indicativo": SEGUNDO_INDICATIVO}]


def test_un_fallo_de_servidor_en_una_estacion_no_detiene_la_descarga(
    tmp_path: Path, mock_http: Any, pausas: list[float], clave_en_entorno: str
) -> None:
    # Arrange
    mock_http.add(responses.GET, URL_INVENTARIO, json=_respuesta_api(URL_DATOS_INVENTARIO))
    mock_http.add(responses.GET, URL_DATOS_INVENTARIO, json=INVENTARIO_DOS)
    mock_http.add(responses.GET, URL_MENSUALES, status=500, json={})
    mock_http.add(responses.GET, URL_MENSUALES_SEGUNDA, json=_respuesta_api(URL_DATOS_MENSUALES))
    mock_http.add(responses.GET, URL_DATOS_MENSUALES, json=_mensuales(2023, 12))

    # Act
    ruta_clima = aemet.descargar(carpeta=tmp_path, hoy=HOY)

    # Assert
    assert not aemet._ruta_estacion(tmp_path, CONFIG, INDICATIVO, ANIO_INI, ANIO_FIN).exists()
    assert aemet._ruta_estacion(tmp_path, CONFIG, SEGUNDO_INDICATIVO, ANIO_INI, ANIO_FIN).exists()
    clima = pd.read_parquet(ruta_clima)
    assert clima["indicativo"].tolist() == [SEGUNDO_INDICATIVO]
    meta = json.loads((tmp_path / "_meta.json").read_text(encoding="utf-8"))
    assert "no descargadas en esta ejecución: 1" in meta["descripcion"]


def test_una_clave_rechazada_detiene_la_descarga(
    tmp_path: Path, mock_http: Any, pausas: list[float], clave_en_entorno: str
) -> None:
    # Arrange
    mock_http.add(responses.GET, URL_INVENTARIO, json=_respuesta_api(URL_DATOS_INVENTARIO))
    mock_http.add(responses.GET, URL_DATOS_INVENTARIO, json=INVENTARIO_DOS)
    mock_http.add(responses.GET, URL_MENSUALES, status=401, json={})

    # Act / Assert
    with pytest.raises(aemet.ClaveRechazadaError):
        aemet.descargar(carpeta=tmp_path, hoy=HOY)
    assert len(mock_http.calls) == 3


def test_clima_estaciones_solo_incluye_estaciones_con_datos_y_renombra_columnas() -> None:
    # Arrange
    estaciones = pd.DataFrame(
        [
            {
                "indicativo": INDICATIVO,
                "nombre": "A",
                "provincia": "P",
                "latitud_dec": 40.0,
                "longitud_dec": -3.0,
                "altitud_m": 600.0,
                "tm_anual_c": 15.0,
                "tmax_abs_c": 38.0,
                "dias_calor_anual": 20.0,
                "anios_validos": 3,
                "variable_calor": "nt_30",
            },
            {
                "indicativo": SEGUNDO_INDICATIVO,
                "nombre": "B",
                "provincia": "Q",
                "latitud_dec": 41.0,
                "longitud_dec": -2.0,
                "altitud_m": 10.0,
                "tm_anual_c": None,
                "tmax_abs_c": None,
                "dias_calor_anual": None,
                "anios_validos": 0,
                "variable_calor": "nt_30",
            },
        ]
    )

    # Act
    clima = aemet.construir_clima_estaciones(estaciones)

    # Assert
    assert list(clima.columns) == aemet.COLUMNAS_CLIMA
    assert clima["indicativo"].tolist() == [INDICATIVO]
    assert clima.loc[0, "lat"] == 40.0
    assert clima.loc[0, "temp_max_abs"] == 38.0
    assert clima.loc[0, "variable_dias_calor"] == "nt_30"
