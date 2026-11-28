"""Ingesta de AEMET OpenData: inventario de estaciones y resumen climático por estación.

Cada petición a la API devuelve un JSON con una URL `datos` que se pide en un segundo paso.
Se guarda el JSON del inventario y una respuesta por estación (reanudable: no repite lo ya
descargado). Con esos ficheros se generan `valores_anuales.parquet` (un año por fila) y
`clima_estaciones.parquet` (una estación con datos por fila, con temperatura media, máxima
absoluta y días con máxima ≥ 30 °C).

La clave se lee de la variable `AEMET_API_KEY` (fichero `.env` en la raíz del repo) y se envía
en la cabecera `api_key`; nunca se imprime ni aparece en mensajes de error.

Punto de entrada: ``uv run python -m p3_planificacion_cpd.ingesta.aemet``.
"""

import json
import logging
import os
import re
import time
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from dotenv import load_dotenv

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import crear_sesion, guardar_meta

logger = logging.getLogger(__name__)

FUENTE = "aemet"
CONFIG_FUENTE = "fuentes/aemet"
CODIGO_OK = 200
CODIGO_SIN_DATOS = 404
CODIGOS_CLAVE_RECHAZADA = (401, 403)
PATRON_INDICATIVO = re.compile(r"[A-Za-z0-9]+")
PATRON_COORDENADA = re.compile(r"^\s*(\d+)\D*(\d{2})\D*(\d{2})\D*([NSEOW])\s*$", re.IGNORECASE)
PATRON_NUMERO = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?)")
PATRON_FECHA_MENSUAL = re.compile(r"^(\d{4})-(\d{1,2})$")
HEMISFERIOS_NEGATIVOS = ("S", "W", "O")
SEGUNDOS_POR_MINUTO = 60
MINUTOS_POR_GRADO = 60
MESES_POR_ANIO = 12
SEPARADOR_DECIMAL_COMA = ","
COLUMNAS_ANUALES = [
    "indicativo",
    "anio",
    "tmed_anual_c",
    "tmax_absoluta_c",
    "dias_tmax_ge_30",
    "meses_con_datos",
]
COLUMNAS_ESTACIONES = [
    "indicativo",
    "nombre",
    "provincia",
    "latitud_dec",
    "longitud_dec",
    "altitud_m",
    "tm_anual_c",
    "tmax_abs_c",
    "dias_calor_anual",
    "anios_validos",
    "variable_calor",
]


NOMBRES_CLIMA = {
    "latitud_dec": "lat",
    "longitud_dec": "lon",
    "altitud_m": "altitud",
    "tm_anual_c": "temp_media_anual",
    "tmax_abs_c": "temp_max_abs",
    "dias_calor_anual": "dias_calor",
    "variable_calor": "variable_dias_calor",
}
COLUMNAS_CLIMA = [
    "indicativo",
    "nombre",
    "provincia",
    "lat",
    "lon",
    "altitud",
    "temp_media_anual",
    "temp_max_abs",
    "dias_calor",
    "variable_dias_calor",
    "anios_validos",
]


class ClaveAemetError(RuntimeError):
    """Falta la clave de AEMET en el entorno."""


class AemetApiError(RuntimeError):
    """La API de AEMET no devolvió datos utilizables (sin exponer la clave)."""


class ClaveRechazadaError(AemetApiError):
    """AEMET rechazó la clave (401/403): no tiene sentido seguir con el resto de estaciones."""


def cargar_config() -> dict[str, Any]:
    """Lee `config/fuentes/aemet.yaml`."""
    return cargar_yaml(CONFIG_FUENTE)


def obtener_clave(nombre_variable: str) -> str:
    """Devuelve la clave de AEMET desde `.env` de la raíz o del entorno.

    Lanza ClaveAemetError si no está definida o está vacía; el mensaje no contiene su valor.
    """
    load_dotenv(rutas.RAIZ / ".env", override=False)
    clave = os.environ.get(nombre_variable, "").strip()
    if not clave:
        raise ClaveAemetError(
            f"Falta la variable {nombre_variable}: defínela en el fichero .env de la raíz "
            "del repo antes de descargar AEMET."
        )
    return clave


def enmascarar(texto: str, clave: str) -> str:
    """Sustituye la clave por «***» en cualquier texto que vaya a registrarse o mostrarse."""
    return texto.replace(clave, "***") if clave else texto


def parsear_coordenada(texto: str) -> float:
    """Convierte una coordenada AEMET en grados-minutos-segundos a grados decimales.

    Acepta el formato compacto de la API («394924N», «025309E»: grados con 2 dígitos en
    latitud y en longitud 2 o 3, minutos y segundos con 2) y también con separadores.
    Lanza ValueError si no encaja con el patrón.
    """
    coincidencia = PATRON_COORDENADA.match(texto or "")
    if coincidencia is None:
        raise ValueError(f"Coordenada no reconocida: {texto!r}")
    grados, minutos, segundos, hemisferio = coincidencia.groups()
    decimal = (
        int(grados)
        + int(minutos) / MINUTOS_POR_GRADO
        + int(segundos) / (MINUTOS_POR_GRADO * SEGUNDOS_POR_MINUTO)
    )
    return -decimal if hemisferio.upper() in HEMISFERIOS_NEGATIVOS else decimal


def rango_anios(anios: int, hoy: date, max_meses: int) -> tuple[int, int]:
    """Devuelve (anio_ini, anio_fin) con los `anios` últimos años completos respecto a `hoy`.

    Lanza ValueError si el rango supera `max_meses` (límite de la API por petición).
    """
    if anios * MESES_POR_ANIO > max_meses:
        raise ValueError(
            f"Un rango de {anios} años supera el máximo de {max_meses} meses por petición"
        )
    anio_fin = hoy.year - 1
    return anio_fin - anios + 1, anio_fin


def descargar(forzar: bool = False, carpeta: Path | None = None, hoy: date | None = None) -> Path:
    """Descarga el inventario y los valores mensuales por estación, y genera los Parquet.

    Es idempotente y reanudable: el inventario y cada estación se guardan en su fichero y no
    se vuelven a pedir salvo con `forzar`. Lanza ClaveAemetError si falta la clave.
    Devuelve la ruta de `clima_estaciones.parquet`.
    """
    config = cargar_config()
    clave = obtener_clave(config["variable_clave"])
    carpeta = carpeta or rutas.BRONZE / FUENTE
    anio_ini, anio_fin = rango_anios(
        config["anios_completos"], hoy or date.today(), config["max_meses_por_peticion"]
    )
    with crear_sesion() as sesion:
        inventario = descargar_inventario(sesion, clave, config, carpeta, forzar)
        fallidas = _descargar_estaciones(
            sesion, clave, config, inventario, carpeta, anio_ini, anio_fin, forzar
        )
    valores = construir_valores_anuales(carpeta, config, anio_ini, anio_fin)
    estaciones = resumir_estaciones(inventario, valores, config)
    clima = construir_clima_estaciones(estaciones)
    valores.to_parquet(carpeta / config["ficheros"]["valores_parquet"], index=False)
    ruta_clima = carpeta / config["ficheros"]["clima_parquet"]
    clima.to_parquet(ruta_clima, index=False)
    guardar_meta(
        carpeta,
        fuente=config["fuente"],
        url=config["url_base"],
        licencia=config["licencia"],
        descripcion=_descripcion_meta(config, anio_ini, anio_fin, estaciones, fallidas),
        filas=len(clima),
    )
    return ruta_clima


def construir_clima_estaciones(estaciones: pd.DataFrame) -> pd.DataFrame:
    """Estaciones con al menos un año válido, con los nombres de columna que espera la limpieza."""
    con_dato = estaciones[estaciones["anios_validos"] > 0]
    return con_dato.rename(columns=NOMBRES_CLIMA)[COLUMNAS_CLIMA].reset_index(drop=True)


def _descargar_estaciones(
    sesion: requests.Session,
    clave: str,
    config: dict[str, Any],
    inventario: pd.DataFrame,
    carpeta: Path,
    anio_ini: int,
    anio_fin: int,
    forzar: bool,
) -> list[str]:
    """Descarga cada estación; un fallo puntual se registra y no detiene el resto.

    Devuelve los indicativos que fallaron (sin fichero: una nueva ejecución los reintenta).
    Una clave rechazada sí detiene la descarga.
    """
    fallidas: list[str] = []
    for indicativo in inventario["indicativo"]:
        try:
            descargar_estacion(
                sesion, clave, config, indicativo, carpeta, anio_ini, anio_fin, forzar
            )
        except ClaveRechazadaError:
            raise
        except AemetApiError as error:
            logger.warning("Estación %s no descargada: %s", indicativo, error)
            fallidas.append(indicativo)
    return fallidas


def _descripcion_meta(
    config: dict[str, Any],
    anio_ini: int,
    anio_fin: int,
    estaciones: pd.DataFrame,
    fallidas: list[str],
) -> str:
    """Descripción de `_meta.json`: rango, cobertura y estaciones que fallaron."""
    con_dato = int((estaciones["anios_validos"] > 0).sum())
    texto_fallos = (
        f" Estaciones no descargadas en esta ejecución: {len(fallidas)} "
        "(reintentar con la misma orden)."
        if fallidas
        else ""
    )
    return (
        f"{config['descripcion']} Años {anio_ini}-{anio_fin}; {len(estaciones)} estaciones "
        f"en el inventario, {con_dato} con al menos un año válido.{texto_fallos}"
    )


def descargar_inventario(
    sesion: requests.Session,
    clave: str,
    config: dict[str, Any],
    carpeta: Path,
    forzar: bool,
) -> pd.DataFrame:
    """Descarga el inventario de estaciones (si falta) y lo devuelve como tabla."""
    ruta_json = carpeta / config["ficheros"]["inventario_json"]
    if ruta_json.exists() and not forzar:
        registros = json.loads(ruta_json.read_text(encoding="utf-8"))
    else:
        url = config["url_base"] + config["endpoints"]["inventario"]
        registros = obtener_datos(sesion, url, clave, config)
        _escribir_json(ruta_json, registros)
    inventario = construir_inventario(registros, config["campos_inventario"])
    inventario.to_parquet(carpeta / config["ficheros"]["inventario_parquet"], index=False)
    return inventario


def construir_inventario(registros: list[dict[str, Any]], campos: dict[str, str]) -> pd.DataFrame:
    """Convierte los registros del inventario en una tabla con coordenadas decimales."""
    filas = [
        {
            "indicativo": str(registro.get(campos["indicativo"], "")),
            "nombre": registro.get(campos["nombre"]),
            "provincia": registro.get(campos["provincia"]),
            "latitud_dec": _coordenada_o_nan(registro.get(campos["latitud"])),
            "longitud_dec": _coordenada_o_nan(registro.get(campos["longitud"])),
            "altitud_m": _numero(registro.get(campos["altitud"])),
        }
        for registro in registros
    ]
    return pd.DataFrame(
        filas,
        columns=["indicativo", "nombre", "provincia", "latitud_dec", "longitud_dec", "altitud_m"],
    )


def descargar_estacion(
    sesion: requests.Session,
    clave: str,
    config: dict[str, Any],
    indicativo: str,
    carpeta: Path,
    anio_ini: int,
    anio_fin: int,
    forzar: bool,
) -> Path | None:
    """Descarga los valores mensuales de una estación (si falta) en su propio fichero.

    Devuelve None si el indicativo no es válido (no se hace petición alguna).
    """
    if not PATRON_INDICATIVO.fullmatch(indicativo):
        logger.warning("Indicativo descartado por formato no válido: %r", indicativo)
        return None
    ruta = _ruta_estacion(carpeta, config, indicativo, anio_ini, anio_fin)
    if ruta.exists() and not forzar:
        return ruta
    url = config["url_base"] + config["endpoints"]["mensuales_anuales"].format(
        anio_ini=anio_ini, anio_fin=anio_fin, indicativo=indicativo
    )
    _escribir_json(ruta, obtener_datos(sesion, url, clave, config))
    return ruta


def obtener_datos(
    sesion: requests.Session, url: str, clave: str, config: dict[str, Any]
) -> list[dict[str, Any]]:
    """Pide `url` con la clave, sigue la URL `datos` y devuelve la lista de registros.

    Una estación sin datos (estado 404 de la API) devuelve lista vacía. Lanza AemetApiError
    si la clave es rechazada o la respuesta no tiene datos.
    """
    cuerpo = _pedir_json(sesion, url, clave, config, con_clave=True)
    estado = cuerpo.get("estado")
    if estado == CODIGO_SIN_DATOS:
        return []
    if estado != CODIGO_OK or "datos" not in cuerpo:
        raise AemetApiError(
            f"Respuesta de AEMET sin datos (estado {estado}): {cuerpo.get('descripcion', '')}"
        )
    return _pedir_json(sesion, cuerpo["datos"], clave, config, con_clave=False)


def construir_valores_anuales(
    carpeta: Path, config: dict[str, Any], anio_ini: int, anio_fin: int
) -> pd.DataFrame:
    """Resume cada estación descargada en el rango de años pedido (una fila por estación y año)."""
    tablas = [
        resumir_anios(ruta.stem.rsplit("_", 1)[0], _leer_json(ruta), config["campos_mensuales"])
        for ruta in _ficheros_estaciones(carpeta, config, anio_ini, anio_fin)
    ]
    tablas_no_vacias = [tabla for tabla in tablas if not tabla.empty]
    if not tablas_no_vacias:
        return pd.DataFrame(columns=COLUMNAS_ANUALES)
    return pd.concat(tablas_no_vacias, ignore_index=True)[COLUMNAS_ANUALES]


def resumir_anios(
    indicativo: str, registros: list[dict[str, Any]], campos: dict[str, str]
) -> pd.DataFrame:
    """Resume por año los registros mensuales de una estación.

    Usa solo los meses 1-12 («AAAA-M»); el mes 13 (total anual de la API) no se usa porque no
    siempre viene informado. Por año: media de las medias mensuales, máxima de las máximas
    absolutas mensuales y suma de los días mensuales con máxima ≥ 30 °C.
    """
    mensuales = [
        {
            "anio": anio,
            "tmed": _numero(registro.get(campos["temperatura_media"])),
            "tmax": _numero(registro.get(campos["temperatura_maxima_absoluta"])),
            "dias": _numero(registro.get(campos["dias_tmax_ge_30"])),
        }
        for registro in registros
        if (anio := _anio_mensual(registro.get(campos["fecha"]))) is not None
    ]
    if not mensuales:
        return pd.DataFrame(columns=COLUMNAS_ANUALES)
    agregado = (
        pd.DataFrame(mensuales)
        .groupby("anio", as_index=False)
        .agg(
            tmed_anual_c=("tmed", "mean"),
            tmax_absoluta_c=("tmax", "max"),
            dias_tmax_ge_30=("dias", "sum"),
            meses_con_datos=("tmed", "count"),
        )
    )
    agregado.insert(0, "indicativo", indicativo)
    return agregado[COLUMNAS_ANUALES]


def resumir_estaciones(
    inventario: pd.DataFrame, valores: pd.DataFrame, config: dict[str, Any]
) -> pd.DataFrame:
    """Una fila por estación del inventario con sus valores medios sobre los años válidos.

    Un año es válido si tiene al menos `minimo_meses_anio` meses con temperatura media. Las
    estaciones sin años válidos conservan las coordenadas y tienen `anios_validos` 0.
    """
    validos = valores[valores["meses_con_datos"] >= config["minimo_meses_anio"]]
    agregados = validos.groupby("indicativo", as_index=False).agg(
        tm_anual_c=("tmed_anual_c", "mean"),
        tmax_abs_c=("tmax_absoluta_c", "max"),
        dias_calor_anual=("dias_tmax_ge_30", "mean"),
        anios_validos=("anio", "count"),
    )
    tabla = inventario.merge(agregados, on="indicativo", how="left")
    tabla["anios_validos"] = tabla["anios_validos"].fillna(0).astype(int)
    tabla["variable_calor"] = config["variable_calor"]
    return tabla[COLUMNAS_ESTACIONES]


def _pedir_json(
    sesion: requests.Session,
    url: str,
    clave: str,
    config: dict[str, Any],
    con_clave: bool,
) -> Any:
    """GET de `url` con pausa posterior. Los reintentos ante 429 y 5xx los hace la sesión."""
    cabeceras = {config["cabecera_clave"]: clave} if con_clave else {}
    try:
        respuesta = sesion.get(url, headers=cabeceras)
    except requests.exceptions.RetryError:
        raise AemetApiError(
            "AEMET no respondió tras los reintentos (límite de peticiones o error del servidor)"
        ) from None
    except requests.exceptions.RequestException as error:
        raise AemetApiError(
            enmascarar(f"Error de red al pedir AEMET: {type(error).__name__}", clave)
        ) from None
    finally:
        time.sleep(config["pausa_entre_peticiones_s"])
    if respuesta.status_code in CODIGOS_CLAVE_RECHAZADA:
        raise ClaveRechazadaError(
            f"AEMET rechazó la clave (HTTP {respuesta.status_code}); revísala en el fichero .env"
        )
    if respuesta.status_code != CODIGO_OK:
        raise AemetApiError(f"AEMET devolvió HTTP {respuesta.status_code} en {url}")
    try:
        return respuesta.json()
    except ValueError:
        raise AemetApiError(f"Respuesta de AEMET que no es JSON: {url}") from None


def _anio_mensual(fecha: Any) -> str | None:
    """Año de un registro mensual «AAAA-M» de meses 1-12; None para totales u otros formatos."""
    coincidencia = PATRON_FECHA_MENSUAL.match(str(fecha or ""))
    if coincidencia is None:
        return None
    anio, mes = coincidencia.groups()
    return anio if 1 <= int(mes) <= MESES_POR_ANIO else None


def _ruta_estacion(
    carpeta: Path, config: dict[str, Any], indicativo: str, anio_ini: int, anio_fin: int
) -> Path:
    """Fichero de una estación para un rango de años: `<indicativo>_<ini>-<fin>.json`."""
    nombre = f"{indicativo}_{anio_ini}-{anio_fin}.json"
    return carpeta / config["ficheros"]["carpeta_estaciones"] / nombre


def _ficheros_estaciones(
    carpeta: Path, config: dict[str, Any], anio_ini: int, anio_fin: int
) -> Iterable[Path]:
    """Ficheros de estaciones del rango de años indicado, ordenados por nombre."""
    carpeta_estaciones = carpeta / config["ficheros"]["carpeta_estaciones"]
    return sorted(carpeta_estaciones.glob(f"*_{anio_ini}-{anio_fin}.json"))


def _escribir_json(ruta: Path, datos: Any) -> None:
    """Escribe JSON en un temporal y lo renombra, para no dejar ficheros a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".part")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)


def _leer_json(ruta: Path) -> list[dict[str, Any]]:
    """Lee un fichero JSON de estación."""
    return json.loads(ruta.read_text(encoding="utf-8"))


def _numero(valor: Any) -> float | None:
    """Número al inicio del valor («40.0(21/ago)» → 40.0; coma decimal admitida).

    Devuelve None si está vacío o no empieza por un número.
    """
    coincidencia = PATRON_NUMERO.match(str(valor)) if valor is not None else None
    if coincidencia is None:
        return None
    return float(coincidencia.group(1).replace(SEPARADOR_DECIMAL_COMA, "."))


def _coordenada_o_nan(valor: Any) -> float:
    """Coordenada en decimal, o NaN si no se puede interpretar (se registra en el log)."""
    try:
        return parsear_coordenada(str(valor))
    except ValueError:
        logger.warning("Coordenada sin interpretar en el inventario de AEMET")
        return float("nan")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logger.info("Resumen por estación de AEMET generado en %s", descargar())
