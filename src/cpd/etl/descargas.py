"""Descarga de ficheros comunes a las fuentes territoriales (cobertura, relieve, agua, OSM…).

Sesión HTTP con reintentos ante errores transitorios (respeta ``Retry-After``), timeout por
petición y ``User-Agent`` genérico (Overpass rechaza las consultas sin él). Las descargas son
idempotentes: si el fichero ya está en ``data/raw`` no se vuelve a pedir. Cada carpeta de
origen guarda un ``_meta.json`` con la URL, la licencia y la fecha de descarga.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

#: User-Agent genérico: identifica el proyecto sin datos personales.
USER_AGENT = "cpd-viabilidad/0.1 (proyecto academico)"
TIMEOUT_S = 60
REINTENTOS = 5
BACKOFF_S = 1
CODIGOS_REINTENTO = (429, 500, 502, 503, 504)
TAMANO_BLOQUE = 65_536
NOMBRE_META = "_meta.json"
SUFIJO_TEMPORAL = ".part"


class SesionConTimeout(requests.Session):
    """Sesión de requests que aplica un timeout a cada petición que no lo indique."""

    def __init__(self, timeout_s: float = TIMEOUT_S) -> None:
        super().__init__()
        self.timeout_s = timeout_s

    def request(self, method: str | bytes, url: str | bytes, **kwargs: Any) -> requests.Response:
        """Hace la petición con el timeout de la sesión salvo que se pase otro."""
        kwargs.setdefault("timeout", self.timeout_s)
        return super().request(method, url, **kwargs)


def crear_sesion(timeout_s: float = TIMEOUT_S) -> requests.Session:
    """Sesión con reintentos y backoff ante 429 y 5xx; al agotarlos lanza ``RetryError``."""
    politica = Retry(
        total=REINTENTOS,
        backoff_factor=BACKOFF_S,
        status_forcelist=CODIGOS_REINTENTO,
        respect_retry_after_header=True,
    )
    adaptador = HTTPAdapter(max_retries=politica)
    sesion = SesionConTimeout(timeout_s)
    sesion.mount("https://", adaptador)
    sesion.mount("http://", adaptador)
    sesion.headers["User-Agent"] = USER_AGENT
    return sesion


def descargar_fichero(url: str, destino: Path, *, forzar: bool = False) -> Path:
    """Descarga ``url`` en ``destino`` si no existe (o si ``forzar``).

    Escribe primero en un temporal y lo renombra al terminar, así que una descarga
    interrumpida nunca deja un fichero a medias con el nombre definitivo.
    """
    if destino.exists() and not forzar:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + SUFIJO_TEMPORAL)
    try:
        with crear_sesion() as sesion, sesion.get(url, stream=True) as respuesta:
            respuesta.raise_for_status()
            with temporal.open("wb") as fichero:
                for bloque in respuesta.iter_content(chunk_size=TAMANO_BLOQUE):
                    fichero.write(bloque)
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
    """Escribe ``_meta.json`` en ``carpeta`` con origen, licencia, filas y fecha de descarga."""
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
    ruta.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta
