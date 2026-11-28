"""Ingesta de indicadores del INE: población por municipio, salario, precio del agua y educación.

Consume la API JSON de tablas (Tempus) del Instituto Nacional de Estadística. Tablas, variables y
etiquetas viven en `config/fuentes/ine.yaml`. Cada indicador queda en
`data/bronze/ine/<indicador>/` con el JSON tal cual llega, una tabla mínima en parquet y su
`_meta.json`.
"""

import json
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import descargar_fichero, guardar_meta

logger = logging.getLogger(__name__)

NOMBRE_CONFIG = "fuentes/ine"
NOMBRE_CARPETA = "ine"
POBLACION = "poblacion"
SALARIO = "salario"
AGUA = "agua"
EDUCACION = "educacion"
AMBITO_NACIONAL = "nacional"
FORMATO_CODIGO_MUNICIPIO = re.compile(r"\d{5}")
COLUMNAS_POBLACION = ["cod_ine", "nombre", "poblacion", "anio"]
COLUMNAS_SALARIO = ["cod_ccaa", "ccaa", "salario_medio_anual_eur", "anio"]
COLUMNAS_AGUA = ["ambito", "eur_m3", "anio"]
COLUMNAS_EDUCACION = ["cod_ccaa", "ccaa", "nivel", "pct_poblacion_16_mas", "anio"]
COLUMNAS_TERRITORIALES = ["cod_ccaa", "ccaa", "valor", "anio"]

Serie = dict[str, Any]
Config = dict[str, Any]
Transformacion = Callable[[list[Serie], Config], pd.DataFrame]


class Etiqueta(NamedTuple):
    """Código y nombre de una categoría de una variable de la tabla (p. ej. una comunidad)."""

    codigo: str
    nombre: str


def descargar(forzar: bool = False) -> Path:
    """Descarga los cuatro indicadores del INE y devuelve la carpeta `data/bronze/ine/`.

    Es idempotente: un JSON de tabla ya descargado no se vuelve a pedir salvo con `forzar`.
    El parquet y el `_meta.json` se regeneran siempre a partir de los JSON locales.
    """
    cfg = cargar_yaml(NOMBRE_CONFIG)
    _descargar_poblacion(cfg, forzar)
    _descargar_tabla_ultimo(cfg, SALARIO, _tabla_salario, forzar)
    _descargar_tabla_ultimo(cfg, AGUA, _tabla_agua, forzar)
    _descargar_tabla_ultimo(cfg, EDUCACION, _tabla_educacion, forzar)
    return rutas.BRONZE / NOMBRE_CARPETA


def _descargar_poblacion(cfg: Config, forzar: bool) -> Path:
    """Descarga el padrón del último año y el de hace `anios_comparacion` años."""
    ajustes = cfg[POBLACION]
    tabla = ajustes["tabla"]
    url_ultimo = _url_tabla(cfg, tabla, cfg["consulta_ultimo"])
    ruta_ultimo = descargar_fichero(
        url_ultimo, _ruta_json(POBLACION, tabla, "ultimo"), forzar=forzar
    )
    series_ultimo = _leer_series(ruta_ultimo)
    anio_base = _anio_mas_reciente(series_ultimo) - ajustes["anios_comparacion"]
    fecha = cfg["fecha_referencia_padron"]
    url_base = _url_tabla(cfg, tabla, f"date={anio_base}{fecha}:{anio_base}{fecha}")
    ruta_base = descargar_fichero(
        url_base, _ruta_json(POBLACION, tabla, str(anio_base)), forzar=forzar
    )
    df = pd.concat(
        [
            _tabla_poblacion(series_ultimo, ajustes),
            _tabla_poblacion(_leer_series(ruta_base), ajustes),
        ],
        ignore_index=True,
    )
    return _guardar_indicador(cfg, POBLACION, df, [url_ultimo, url_base])


def _descargar_tabla_ultimo(
    cfg: Config, indicador: str, transformar: Transformacion, forzar: bool
) -> Path:
    """Descarga el último periodo de la tabla de un indicador y lo convierte en su tabla mínima."""
    tabla = cfg[indicador]["tabla"]
    url = _url_tabla(cfg, tabla, cfg["consulta_ultimo"])
    ruta = descargar_fichero(url, _ruta_json(indicador, tabla, "ultimo"), forzar=forzar)
    df = transformar(_leer_series(ruta), cfg[indicador])
    return _guardar_indicador(cfg, indicador, df, [url])


def _guardar_indicador(cfg: Config, indicador: str, df: pd.DataFrame, urls: list[str]) -> Path:
    """Escribe el parquet mínimo y el `_meta.json` del indicador y devuelve su carpeta."""
    if df.empty:
        raise ValueError(f"El indicador '{indicador}' del INE no tiene filas tras la conversión")
    carpeta = _carpeta_indicador(indicador)
    carpeta.mkdir(parents=True, exist_ok=True)
    df.to_parquet(carpeta / f"{indicador}.parquet", index=False)
    anios = sorted(int(anio) for anio in df["anio"].unique())
    guardar_meta(
        carpeta,
        fuente=cfg["fuente"],
        url=" ; ".join(urls),
        licencia=cfg["licencia"],
        descripcion=f"{cfg[indicador]['descripcion']}. Años: {', '.join(map(str, anios))}.",
        filas=len(df),
    )
    logger.info("INE %s: %d filas (años %s)", indicador, len(df), anios)
    return carpeta


def _url_tabla(cfg: Config, tabla: int, consulta: str) -> str:
    """Compone la URL de los datos de una tabla con su consulta y los metadatos de códigos."""
    return f"{cfg['api_base']}/DATOS_TABLA/{tabla}?{consulta}&{cfg['consulta_metadatos']}"


def _carpeta_indicador(indicador: str) -> Path:
    """Carpeta de bronze de un indicador del INE."""
    return rutas.BRONZE / NOMBRE_CARPETA / indicador


def _ruta_json(indicador: str, tabla: int, sufijo: str) -> Path:
    """Ruta del JSON original de una tabla; el sufijo es `ultimo` o el año de referencia."""
    return _carpeta_indicador(indicador) / f"tabla_{tabla}_{sufijo}.json"


def _leer_series(ruta: Path) -> list[Serie]:
    """Lee un JSON de tabla del INE y falla si la API devolvió un mensaje en vez de series."""
    contenido: Any = json.loads(ruta.read_text(encoding="utf-8"))
    if isinstance(contenido, list) and contenido:
        return contenido
    mensaje = contenido.get("status", "") if isinstance(contenido, dict) else ""
    raise ValueError(f"{ruta.name} no contiene series del INE. Mensaje de la API: '{mensaje}'")


def _etiquetas(serie: Serie) -> dict[int, Etiqueta]:
    """Mapa variable → categoría de una serie, según sus metadatos."""
    return {m["FK_Variable"]: Etiqueta(m["Codigo"], m["Nombre"]) for m in serie["MetaData"]}


def _contiene_etiquetas(serie: Serie, nombres: list[str]) -> bool:
    """Indica si la serie tiene una categoría con cada uno de los nombres pedidos."""
    nombres_serie = {etiqueta.nombre for etiqueta in _etiquetas(serie).values()}
    return set(nombres) <= nombres_serie


def _observaciones(serie: Serie) -> list[tuple[int, float]]:
    """Pares (año, valor) de la serie, descartando los valores secretos o vacíos."""
    return [
        (int(dato["Anyo"]), float(dato["Valor"]))
        for dato in serie["Data"]
        if not dato.get("Secreto", False) and dato["Valor"] is not None
    ]


def _anio_mas_reciente(series: list[Serie]) -> int:
    """Año más reciente con observaciones en el conjunto de series."""
    anios = [anio for serie in series for anio, _ in _observaciones(serie)]
    if not anios:
        raise ValueError("La tabla del padrón no tiene observaciones")
    return max(anios)


def _codigo_municipio(codigo: str) -> str:
    """Valida el código INE de municipio (5 dígitos: provincia y municipio) y lo devuelve."""
    if not FORMATO_CODIGO_MUNICIPIO.fullmatch(codigo):
        raise ValueError(f"Código de municipio del INE no válido: {codigo!r}")
    return codigo


def _tabla_poblacion(series: list[Serie], ajustes: Config) -> pd.DataFrame:
    """Una fila por municipio y año con la población total (sin desglose por sexo)."""
    filas: list[dict[str, Any]] = []
    for serie in series:
        etiquetas = _etiquetas(serie)
        sexo = etiquetas.get(ajustes["variable_sexo"])
        municipio = etiquetas.get(ajustes["variable_municipio"])
        if sexo is None or municipio is None or sexo.nombre != ajustes["etiqueta_sexo_total"]:
            continue
        codigo = _codigo_municipio(municipio.codigo)
        filas += [
            {"cod_ine": codigo, "nombre": municipio.nombre, "poblacion": int(valor), "anio": anio}
            for anio, valor in _observaciones(serie)
        ]
    return pd.DataFrame(filas, columns=COLUMNAS_POBLACION)


def _filas_territoriales(series: list[Serie], ajustes: Config) -> pd.DataFrame:
    """Una fila por comunidad autónoma y año, de las series con todas las etiquetas pedidas."""
    filas: list[dict[str, Any]] = []
    for serie in series:
        ccaa = _etiquetas(serie).get(ajustes["variable_ccaa"])
        if ccaa is None or not _contiene_etiquetas(serie, ajustes["etiquetas"]):
            continue
        filas += [
            {"cod_ccaa": ccaa.codigo, "ccaa": ccaa.nombre, "valor": valor, "anio": anio}
            for anio, valor in _observaciones(serie)
        ]
    return pd.DataFrame(filas, columns=COLUMNAS_TERRITORIALES)


def _tabla_salario(series: list[Serie], ajustes: Config) -> pd.DataFrame:
    """Salario medio anual (€) por comunidad autónoma, ambos sexos."""
    df = _filas_territoriales(series, ajustes)
    return df.rename(columns={"valor": "salario_medio_anual_eur"})[COLUMNAS_SALARIO]


def _tabla_educacion(series: list[Serie], ajustes: Config) -> pd.DataFrame:
    """Porcentaje de población de 16 y más años con educación superior, por comunidad autónoma."""
    df = _filas_territoriales(series, ajustes)
    return df.rename(columns={"valor": "pct_poblacion_16_mas"}).assign(
        nivel=ajustes["nivel_salida"]
    )[COLUMNAS_EDUCACION]


def _tabla_agua(series: list[Serie], ajustes: Config) -> pd.DataFrame:
    """Coste unitario del agua suministrada (euros/m3), solo a nivel nacional en la API."""
    filas = [
        {"ambito": AMBITO_NACIONAL, "eur_m3": valor, "anio": anio}
        for serie in series
        if _contiene_etiquetas(serie, ajustes["etiquetas"])
        for anio, valor in _observaciones(serie)
    ]
    return pd.DataFrame(filas, columns=COLUMNAS_AGUA)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    descargar()
