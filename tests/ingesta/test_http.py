import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import requests
import responses
import urllib3.util.retry
from urllib3.util.retry import Retry

from p3_planificacion_cpd.ingesta.http import (
    NOMBRE_META,
    SUFIJO_TEMPORAL,
    crear_sesion,
    descargar_fichero,
    guardar_meta,
)

URL_FICHERO = "https://datos.example.org/municipios.csv"
USER_AGENT_ESPERADO = "p3-planificacion-cpd/0.1 (proyecto academico)"
TIMEOUT_ESPERADO = 60
RESPUESTA_TRANSITORIA = (503, {"Retry-After": "0"}, b"")
RESPUESTA_OK = (200, {}, b"datos")
REINTENTOS_TOTALES = 5

RespuestaSimulada = tuple[int, dict[str, str], bytes]


@pytest.fixture
def mock_http() -> Iterator[responses.RequestsMock]:
    with responses.RequestsMock() as simulador:
        yield simulador


@contextmanager
def _servidor_local(respuestas: list[RespuestaSimulada]) -> Iterator[tuple[str, list[str]]]:
    """Sirve `respuestas` en orden desde 127.0.0.1 y devuelve la URL base y las rutas pedidas.

    Se usa en lugar de `responses` porque esa librería sustituye HTTPAdapter.send y el
    reintento de urllib3 nunca se ejecutaría. No sale de la máquina local.
    """
    pendientes = list(respuestas)
    peticiones: list[str] = []

    class Manejador(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (nombre fijado por http.server)
            peticiones.append(self.path)
            estado, cabeceras, cuerpo = pendientes.pop(0)
            self.send_response(estado)
            for nombre, valor in cabeceras.items():
                self.send_header(nombre, valor)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, format: str, *args: object) -> None:
            """Silencia el registro por stderr del servidor de prueba."""

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        yield f"http://127.0.0.1:{servidor.server_port}", peticiones
    finally:
        servidor.shutdown()
        servidor.server_close()
        hilo.join()


def test_user_agent_es_generico_y_sin_datos_personales():
    # Arrange / Act
    sesion = crear_sesion()

    # Assert
    assert sesion.headers["User-Agent"] == USER_AGENT_ESPERADO


def test_reintentos_cubren_los_codigos_transitorios_con_backoff_y_retry_after():
    # Arrange
    sesion = crear_sesion()

    # Act
    politica = sesion.get_adapter("https://datos.example.org").max_retries

    # Assert
    assert isinstance(politica, Retry)
    assert politica.total == REINTENTOS_TOTALES
    assert politica.backoff_factor == 1
    assert politica.respect_retry_after_header is True
    assert {429, 500, 502, 503, 504} <= set(politica.status_forcelist)
    assert 404 not in politica.status_forcelist


def test_timeout_por_defecto_es_de_sesenta_segundos(mock_http: responses.RequestsMock):
    # Arrange
    mock_http.add(responses.GET, URL_FICHERO, body=b"x")

    # Act
    crear_sesion().get(URL_FICHERO)

    # Assert
    assert mock_http.calls[0].request.req_kwargs["timeout"] == TIMEOUT_ESPERADO


def test_descargar_fichero_escribe_el_contenido_y_crea_la_carpeta(
    mock_http: responses.RequestsMock, tmp_path: Path
):
    # Arrange
    mock_http.add(responses.GET, URL_FICHERO, body=b"municipio;poblacion\n")
    destino = tmp_path / "bronze" / "fuente" / "municipios.csv"

    # Act
    resultado = descargar_fichero(URL_FICHERO, destino)

    # Assert
    assert resultado == destino
    assert destino.read_bytes() == b"municipio;poblacion\n"
    assert not destino.with_name(destino.name + SUFIJO_TEMPORAL).exists()


def test_descargar_fichero_no_repite_la_peticion_si_ya_existe(
    mock_http: responses.RequestsMock, tmp_path: Path
):
    # Arrange: sin respuesta registrada, cualquier petición fallaría con ConnectionError
    destino = tmp_path / "municipios.csv"
    destino.write_bytes(b"ya descargado")

    # Act
    descargar_fichero(URL_FICHERO, destino)

    # Assert
    assert len(mock_http.calls) == 0
    assert destino.read_bytes() == b"ya descargado"


def test_descargar_fichero_con_forzar_vuelve_a_descargar(
    mock_http: responses.RequestsMock, tmp_path: Path
):
    # Arrange
    mock_http.add(responses.GET, URL_FICHERO, body=b"nuevo")
    destino = tmp_path / "municipios.csv"
    destino.write_bytes(b"viejo")

    # Act
    descargar_fichero(URL_FICHERO, destino, forzar=True)

    # Assert
    assert len(mock_http.calls) == 1
    assert destino.read_bytes() == b"nuevo"


def test_descargar_fichero_no_deja_nada_si_el_servidor_responde_404(
    mock_http: responses.RequestsMock, tmp_path: Path
):
    # Arrange
    mock_http.add(responses.GET, URL_FICHERO, status=404)
    destino = tmp_path / "municipios.csv"

    # Act / Assert
    with pytest.raises(requests.HTTPError):
        descargar_fichero(URL_FICHERO, destino)
    assert not destino.exists()
    assert not destino.with_name(destino.name + SUFIJO_TEMPORAL).exists()


def test_reintenta_un_503_y_despues_descarga_el_fichero(tmp_path: Path):
    # Arrange
    destino = tmp_path / "municipios.csv"

    # Act
    with _servidor_local([RESPUESTA_TRANSITORIA, RESPUESTA_OK]) as (base, peticiones):
        descargar_fichero(f"{base}/municipios.csv", destino)

    # Assert
    assert destino.read_bytes() == b"datos"
    assert len(peticiones) == 2


def test_falla_si_el_503_persiste_tras_agotar_los_reintentos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    # Arrange: los backoff reales sumarían ~30 s; se anulan las esperas de urllib3
    monkeypatch.setattr(urllib3.util.retry.time, "sleep", lambda _segundos: None)
    destino = tmp_path / "municipios.csv"
    respuestas = [RESPUESTA_TRANSITORIA] * (REINTENTOS_TOTALES + 1)

    # Act / Assert
    with _servidor_local(respuestas) as (base, peticiones):
        with pytest.raises(requests.exceptions.RetryError):
            descargar_fichero(f"{base}/municipios.csv", destino)
        assert len(peticiones) == REINTENTOS_TOTALES + 1
    assert not destino.exists()
    assert not destino.with_name(destino.name + SUFIJO_TEMPORAL).exists()


def test_guardar_meta_escribe_los_campos_y_la_fecha_iso(tmp_path: Path):
    # Arrange
    carpeta = tmp_path / "bronze" / "municipios"

    # Act
    ruta = guardar_meta(
        carpeta,
        fuente="INE",
        url=URL_FICHERO,
        licencia="CC BY 4.0",
        descripcion="Municipios de España",
        filas=8131,
    )

    # Assert
    assert ruta == carpeta / NOMBRE_META
    meta: dict[str, Any] = json.loads(ruta.read_text(encoding="utf-8"))
    assert set(meta) == {
        "fuente",
        "url",
        "licencia",
        "descripcion",
        "filas",
        "fecha_descarga",
    }
    assert meta["fuente"] == "INE"
    assert meta["url"] == URL_FICHERO
    assert meta["licencia"] == "CC BY 4.0"
    assert meta["filas"] == 8131
    fecha = datetime.fromisoformat(meta["fecha_descarga"])
    assert fecha.tzinfo is not None


def test_guardar_meta_deja_filas_nulas_si_no_se_conocen(tmp_path: Path):
    # Arrange / Act
    ruta = guardar_meta(
        tmp_path,
        fuente="IGN",
        url=URL_FICHERO,
        licencia="CC BY 4.0",
        descripcion="Sismicidad",
    )

    # Assert
    meta = json.loads(ruta.read_text(encoding="utf-8"))
    assert meta["filas"] is None
