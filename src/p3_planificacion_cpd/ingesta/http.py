"""Cliente HTTP común a todas las descargas: reintentos con backoff, timeout y user-agent.

Los parámetros (timeout, reintentos, user-agent, tamaño de bloque) viven en `config/ingesta.yaml`.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from p3_planificacion_cpd.config import cargar_yaml

NOMBRE_CONFIG_INGESTA = "ingesta"
NOMBRE_META = "_meta.json"
SUFIJO_TEMPORAL = ".part"
INDENTACION_META = 2


class SesionConTimeout(requests.Session):
    """Sesión de requests que aplica un timeout a cada petición que no lo indique."""

    def __init__(self, timeout_segundos: float) -> None:
        super().__init__()
        self.timeout_segundos = timeout_segundos

    def request(self, method: str | bytes, url: str | bytes, **kwargs: Any) -> requests.Response:
        """Hace la petición con el timeout de la sesión salvo que se pase otro explícito."""
        kwargs.setdefault("timeout", self.timeout_segundos)
        return super().request(method, url, **kwargs)


def crear_sesion() -> requests.Session:
    """Crea una sesión con reintentos ante errores transitorios, timeout y user-agent genérico.

    Los reintentos (urllib3 `Retry`) cubren los códigos de `config/ingesta.yaml` y respetan
    la cabecera Retry-After. Al agotarlos, requests lanza RetryError.
    """
    parametros = _parametros_ingesta()
    reintentos = parametros["reintentos"]
    politica = Retry(
        total=reintentos["total"],
        backoff_factor=reintentos["backoff_factor"],
        status_forcelist=reintentos["codigos_estado"],
        respect_retry_after_header=reintentos["respetar_retry_after"],
    )
    adaptador = HTTPAdapter(max_retries=politica)
    sesion = SesionConTimeout(timeout_segundos=parametros["timeout_segundos"])
    sesion.mount("https://", adaptador)
    sesion.mount("http://", adaptador)
    sesion.headers["User-Agent"] = parametros["user_agent"]
    return sesion


def descargar_fichero(url: str, destino: Path, *, forzar: bool = False) -> Path:
    """Descarga `url` en `destino` de forma idempotente.

    Si `destino` ya existe y `forzar` es falso, no hace ninguna petición. Si no, escribe en un
    temporal junto al destino y lo renombra al terminar; ante un error borra el temporal.
    """
    if destino.exists() and not forzar:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + SUFIJO_TEMPORAL)
    try:
        _volcar_respuesta(url, temporal)
        temporal.replace(destino)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
    return destino


def guardar_meta(
    carpeta: Path,
    *,
    fuente: str,
    url: str,
    licencia: str,
    descripcion: str,
    filas: int | None = None,
) -> Path:
    """Escribe `_meta.json` en `carpeta` con origen, licencia, filas y fecha ISO de descarga."""
    carpeta.mkdir(parents=True, exist_ok=True)
    meta = {
        "fuente": fuente,
        "url": url,
        "licencia": licencia,
        "descripcion": descripcion,
        "filas": filas,
        "fecha_descarga": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    ruta = carpeta / NOMBRE_META
    ruta.write_text(
        json.dumps(meta, ensure_ascii=False, indent=INDENTACION_META) + "\n",
        encoding="utf-8",
    )
    return ruta


def _parametros_ingesta() -> dict[str, Any]:
    """Lee los parámetros comunes de descarga de `config/ingesta.yaml`."""
    return cargar_yaml(NOMBRE_CONFIG_INGESTA)


def _volcar_respuesta(url: str, destino: Path) -> None:
    """Descarga `url` en streaming y escribe el cuerpo en `destino`."""
    tamano_bloque = _parametros_ingesta()["descarga"]["tamano_bloque_bytes"]
    with crear_sesion() as sesion, sesion.get(url, stream=True) as respuesta:
        respuesta.raise_for_status()
        with destino.open("wb") as fichero:
            for bloque in respuesta.iter_content(chunk_size=tamano_bloque):
                fichero.write(bloque)
