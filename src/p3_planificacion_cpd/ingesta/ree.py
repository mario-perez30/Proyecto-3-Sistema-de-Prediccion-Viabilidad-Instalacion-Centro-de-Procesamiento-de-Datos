"""Ingesta de Red Eléctrica de España (REData): renovables por CCAA, precio del mercado y demanda.

Pide la API abierta por trozos (un año para la renovable y la demanda, un mes para los precios)
porque REData rechaza rangos largos. Cada respuesta se guarda tal cual en
`data/bronze/ree/json/<widget>/`; después se generan tres tablas mínimas en `data/bronze/ree/`.
Parámetros, ámbitos y widgets en `config/fuentes/ree.yaml`.
"""

import argparse
import json
import logging
import math
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pandas as pd
import requests

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import descargar_fichero, guardar_meta

LOGGER = logging.getLogger(__name__)

NOMBRE_FUENTE = "ree"
NOMBRE_CONFIG = f"fuentes/{NOMBRE_FUENTE}"
SUBCARPETA_JSON = "json"
EXTENSION_JSON = ".json"
EXTENSION_TABLA = ".parquet"
HORA_INICIO = "00:00"
HORA_FIN = "23:59"
LONGITUD_FECHA = 10  # 'AAAA-MM-DD' al principio de un instante ISO 8601
FACTOR_PORCENTAJE = 100.0
CLAVE_PAUSA = "pausa_entre_peticiones_segundos"
CLAVE_INCLUIDAS = "included"

CLAVE_RENOVABLE = "renovable"
CLAVE_PRECIOS = "precios"
CLAVE_DEMANDA = "demanda"
TABLA_RENOVABLE = "renovable_ccaa"
TABLA_PRECIOS = "precios_diarios"
TABLA_DEMANDA = "demanda_diaria"
TITULO_RENOVABLE = "Renovable"
TITULO_NO_RENOVABLE = "No renovable"
TITULO_DEMANDA = "Demanda"

COLUMNAS_RENOVABLE = [
    "cod_ccaa",
    "nombre_ccaa",
    "anio",
    "renovable_mwh",
    "total_mwh",
    "pct_renovable",
]
COLUMNAS_PRECIOS = ["fecha_hora", "tipo_precio", "precio_eur_mwh"]
COLUMNAS_DEMANDA = ["fecha", "demanda_mwh"]


class RespuestaREEError(ValueError):
    """La API respondió sin series utilizables (error en el cuerpo o JSON sin `included`)."""


@dataclass(frozen=True)
class AmbitoCcaa:
    """Región de REData: código INE de la CCAA y parámetros `geo_limit` / `geo_ids`."""

    cod: str
    nombre: str
    geo_limit: str
    geo_id: int


@dataclass(frozen=True)
class Peticion:
    """Una petición a la API que produce un JSON en bronze.

    `volatil` marca los periodos que aún no han terminado: se vuelven a pedir en cada ejecución.
    """

    tabla: str
    periodo: str
    url: str
    destino: Path
    volatil: bool
    ambito: AmbitoCcaa | None = None


def descargar(forzar: bool = False) -> Path:
    """Descarga las series de REData y deja las tablas de `data/bronze/ree/` al día.

    Idempotente: no vuelve a pedir los periodos ya descargados, salvo los que aún están en curso
    (mes o año en curso) o si `forzar` es verdadero. Devuelve la carpeta bronze de la fuente.
    """
    return _ejecutar(_carpeta_fuente(), _configuracion(), date.today(), forzar)


def planificar_peticiones(config: dict[str, Any], hoy: date) -> list[Peticion]:
    """Lista todas las peticiones necesarias hasta `hoy` según la configuración."""
    return [
        *_peticiones_renovable(config, hoy),
        *_peticiones_precios(config, hoy),
        *_peticiones_demanda(config, hoy),
    ]


def _ejecutar(carpeta: Path, config: dict[str, Any], hoy: date, forzar: bool) -> Path:
    """Descarga lo que falta y reconstruye las tablas si algo cambió."""
    peticiones = planificar_peticiones(config, hoy)
    descargadas, fallidas = _obtener_peticiones(peticiones, forzar, config[CLAVE_PAUSA])
    if forzar or descargadas or not _tablas_completas(carpeta):
        _escribir_bronze(carpeta, config, peticiones, fallidas)
    return carpeta


def _obtener_peticiones(
    peticiones: list[Peticion], forzar: bool, pausa_segundos: float
) -> tuple[int, list[str]]:
    """Ejecuta las peticiones pendientes. Devuelve cuántas se descargaron y cuáles fallaron."""
    descargadas = 0
    fallidas: list[str] = []
    for peticion in peticiones:
        if not _requiere_descarga(peticion, forzar):
            continue
        try:
            _descargar_peticion(peticion)
        except (requests.RequestException, ValueError) as error:
            LOGGER.warning(
                "Sin datos de REE para %s %s: %s", peticion.tabla, peticion.periodo, error
            )
            fallidas.append(f"{peticion.tabla} {peticion.periodo}: {error}")
            continue
        descargadas += 1
        time.sleep(pausa_segundos)
    return descargadas, fallidas


def _requiere_descarga(peticion: Peticion, forzar: bool) -> bool:
    """Indica si hay que hacer la petición: no existe, está en curso o se fuerza."""
    return forzar or peticion.volatil or not peticion.destino.exists()


def _descargar_peticion(peticion: Peticion) -> None:
    """Guarda la respuesta en bronze; si el cuerpo no trae series, borra el fichero."""
    descargar_fichero(peticion.url, peticion.destino, forzar=True)
    try:
        _leer_respuesta(peticion.destino)
    except ValueError:
        peticion.destino.unlink(missing_ok=True)
        raise


def _peticiones_renovable(config: dict[str, Any], hoy: date) -> list[Peticion]:
    """Un año completo por CCAA: los últimos `anios_renovable` años cerrados."""
    anios = range(hoy.year - config["anios_renovable"], hoy.year)
    return [
        _construir_peticion(
            config,
            clave=CLAVE_RENOVABLE,
            periodo=str(anio),
            inicio=date(anio, 1, 1),
            fin=date(anio, 12, 31),
            hoy=hoy,
            geo=_geo_ambito(ambito),
            ambito=ambito,
        )
        for ambito in _ambitos_ccaa(config)
        for anio in anios
    ]


def _peticiones_precios(config: dict[str, Any], hoy: date) -> list[Peticion]:
    """Un mes por petición desde `inicio_historico`; el precio spot y el PVPC vienen juntos."""
    return [
        _construir_peticion(
            config,
            clave=CLAVE_PRECIOS,
            periodo=etiqueta,
            inicio=inicio,
            fin=fin,
            hoy=hoy,
            geo={},
        )
        for etiqueta, inicio, fin in _periodos(_inicio_historico(config), hoy, "M")
    ]


def _peticiones_demanda(config: dict[str, Any], hoy: date) -> list[Peticion]:
    """Un año por petición de demanda diaria peninsular desde `inicio_historico`."""
    return [
        _construir_peticion(
            config,
            clave=CLAVE_DEMANDA,
            periodo=etiqueta,
            inicio=inicio,
            fin=fin,
            hoy=hoy,
            geo=_geo_peninsular(config),
        )
        for etiqueta, inicio, fin in _periodos(_inicio_historico(config), hoy, "Y")
    ]


def _construir_peticion(
    config: dict[str, Any],
    *,
    clave: str,
    periodo: str,
    inicio: date,
    fin: date,
    hoy: date,
    geo: dict[str, Any],
    ambito: AmbitoCcaa | None = None,
) -> Peticion:
    """Compone la URL del widget y el destino del JSON para un periodo."""
    widget = config["widgets"][clave]
    parametros = {
        "start_date": f"{inicio.isoformat()}T{HORA_INICIO}",
        "end_date": f"{fin.isoformat()}T{HORA_FIN}",
        "time_trunc": widget["time_trunc"],
        **geo,
    }
    url = f"{config['api_base']}/{widget['categoria']}/{widget['widget']}"
    url = f"{url}?{urlencode(parametros, safe=':')}"
    nombre = periodo if ambito is None else f"{ambito.cod}_{periodo}"
    destino = _carpeta_json() / clave / f"{nombre}{EXTENSION_JSON}"
    return Peticion(
        tabla=clave,
        periodo=periodo,
        url=url,
        destino=destino,
        volatil=fin >= hoy,
        ambito=ambito,
    )


def _periodos(inicio: date, hasta: date, frecuencia: str) -> list[tuple[str, date, date]]:
    """Trozos de calendario (`M` mes, `Y` año) entre dos fechas, recortados a `hasta`."""
    return [
        (str(periodo), max(periodo.start_time.date(), inicio), min(periodo.end_time.date(), hasta))
        for periodo in pd.period_range(inicio, hasta, freq=frecuencia)
    ]


def _geo_ambito(ambito: AmbitoCcaa) -> dict[str, Any]:
    """Parámetros geográficos de REData para una CCAA o ciudad autónoma."""
    return {
        "geo_trunc": "electric_system",
        "geo_limit": ambito.geo_limit,
        "geo_ids": ambito.geo_id,
    }


def _geo_peninsular(config: dict[str, Any]) -> dict[str, Any]:
    """Parámetros geográficos del sistema peninsular, de `ambito_demanda_peninsular`."""
    ambito = config["ambito_demanda_peninsular"]
    return {
        "geo_trunc": ambito["geo_trunc"],
        "geo_limit": ambito["geo_limit"],
        "geo_ids": ambito["geo_id"],
    }


def _ambitos_ccaa(config: dict[str, Any]) -> list[AmbitoCcaa]:
    """Ámbitos de las 17 CCAA y de Ceuta y Melilla, en el orden de `config/fuentes/ree.yaml`."""
    return [AmbitoCcaa(**entrada) for entrada in config["ccaa"]]


def _inicio_historico(config: dict[str, Any]) -> date:
    """Primer día de la serie histórica."""
    return date.fromisoformat(str(config["inicio_historico"]))


def _escribir_bronze(
    carpeta: Path, config: dict[str, Any], peticiones: list[Peticion], fallidas: list[str]
) -> None:
    """Genera las tres tablas en parquet y el `_meta.json` de la fuente."""
    carpeta.mkdir(parents=True, exist_ok=True)
    tablas = {
        TABLA_RENOVABLE: _tabla_renovable(peticiones),
        TABLA_PRECIOS: _tabla_precios(peticiones),
        TABLA_DEMANDA: _tabla_demanda(peticiones),
    }
    for nombre, tabla in tablas.items():
        tabla.to_parquet(carpeta / f"{nombre}{EXTENSION_TABLA}", index=False)
    guardar_meta(
        carpeta,
        fuente=NOMBRE_FUENTE,
        url=config["api_base"],
        licencia=config["licencia"],
        descripcion=_descripcion(tablas, config, fallidas),
        filas=sum(len(tabla) for tabla in tablas.values()),
    )


def _descripcion(
    tablas: dict[str, pd.DataFrame], config: dict[str, Any], fallidas: list[str]
) -> str:
    """Texto de `_meta.json`: filas por tabla, widgets usados y periodos sin datos."""
    filas = ", ".join(f"{nombre} {len(tabla)} filas" for nombre, tabla in tablas.items())
    widgets = "; ".join(
        f"{w['widget']} (time_trunc={w['time_trunc']})" for w in config["widgets"].values()
    )
    sin_datos = "; ".join(fallidas) if fallidas else "ninguno"
    return f"Tablas: {filas}. Widgets: {widgets}. Periodos sin datos en la API: {sin_datos}."


def _tabla_renovable(peticiones: list[Peticion]) -> pd.DataFrame:
    """Una fila por CCAA y año: renovable, total (renovable + no renovable) y porcentaje."""
    filas = [
        _fila_renovable(p.ambito, p.periodo, _leer_respuesta(p.destino))
        for p in _existentes(peticiones, CLAVE_RENOVABLE)
        if p.ambito is not None
    ]
    return pd.DataFrame(filas, columns=COLUMNAS_RENOVABLE)


def _fila_renovable(ambito: AmbitoCcaa, periodo: str, respuesta: dict[str, Any]) -> dict[str, Any]:
    """Convierte la respuesta anual de un ámbito en una fila de la tabla renovable."""
    series = _series(respuesta)
    renovable = _primer_valor(series, TITULO_RENOVABLE)
    total = renovable + _primer_valor(series, TITULO_NO_RENOVABLE)
    return {
        "cod_ccaa": ambito.cod,
        "nombre_ccaa": ambito.nombre,
        "anio": int(periodo),
        "renovable_mwh": renovable,
        "total_mwh": total,
        "pct_renovable": _porcentaje(renovable, total),
    }


def _tabla_precios(peticiones: list[Peticion]) -> pd.DataFrame:
    """Precios por hora (o cuarto de hora, según la API) agregados a media diaria por tipo."""
    intervalos = pd.DataFrame(
        [
            (fecha_hora, tipo, valor)
            for p in _existentes(peticiones, CLAVE_PRECIOS)
            for tipo, valores in _series(_leer_respuesta(p.destino)).items()
            for fecha_hora, valor in valores
        ],
        columns=COLUMNAS_PRECIOS,
    )
    intervalos["fecha"] = pd.to_datetime(intervalos["fecha_hora"].str[:LONGITUD_FECHA])
    return (
        intervalos.groupby(["fecha", "tipo_precio"], as_index=False)
        .agg(precio_eur_mwh=("precio_eur_mwh", "mean"), intervalos=("precio_eur_mwh", "size"))
        .sort_values(["fecha", "tipo_precio"], ignore_index=True)
    )


def _tabla_demanda(peticiones: list[Peticion]) -> pd.DataFrame:
    """Demanda diaria del sistema peninsular."""
    filas = [
        (_fecha_local(fecha_hora), valor)
        for p in _existentes(peticiones, CLAVE_DEMANDA)
        for fecha_hora, valor in _serie(_leer_respuesta(p.destino), TITULO_DEMANDA)
    ]
    tabla = pd.DataFrame(filas, columns=COLUMNAS_DEMANDA)
    tabla["fecha"] = pd.to_datetime(tabla["fecha"])
    return tabla.sort_values("fecha", ignore_index=True)


def _existentes(peticiones: list[Peticion], clave: str) -> list[Peticion]:
    """Peticiones de un widget cuyo JSON ya está en bronze."""
    return [p for p in peticiones if p.tabla == clave and p.destino.exists()]


def _tablas_completas(carpeta: Path) -> bool:
    """Indica si están las tres tablas de la fuente."""
    nombres = [TABLA_RENOVABLE, TABLA_PRECIOS, TABLA_DEMANDA]
    return all((carpeta / f"{nombre}{EXTENSION_TABLA}").exists() for nombre in nombres)


def _leer_respuesta(ruta: Path) -> dict[str, Any]:
    """Lee un JSON de bronze y comprueba que trae series (`included`)."""
    with ruta.open(encoding="utf-8") as fichero:
        respuesta = json.load(fichero)
    if not isinstance(respuesta, dict) or CLAVE_INCLUIDAS not in respuesta:
        detalle = respuesta.get("errors", respuesta) if isinstance(respuesta, dict) else respuesta
        raise RespuestaREEError(f"respuesta sin series en {ruta.name}: {detalle}")
    return respuesta


def _series(respuesta: dict[str, Any]) -> dict[str, list[tuple[str, float]]]:
    """Mapa título de serie → lista de (instante ISO, valor) de la respuesta de REData."""
    return {
        item["attributes"]["title"]: [
            (valor["datetime"], float(valor["value"])) for valor in item["attributes"]["values"]
        ]
        for item in respuesta[CLAVE_INCLUIDAS]
    }


def _serie(respuesta: dict[str, Any], titulo: str) -> list[tuple[str, float]]:
    """Valores de una serie concreta; error explícito si la respuesta no la trae."""
    valores = _series(respuesta).get(titulo)
    if valores is None:
        raise RespuestaREEError(f"falta la serie '{titulo}' en la respuesta de REData")
    return valores


def _primer_valor(series: dict[str, list[tuple[str, float]]], titulo: str) -> float:
    """Primer valor de una serie anual (cada año de la renovable tiene un único valor)."""
    valores = series.get(titulo)
    if not valores:
        raise RespuestaREEError(f"falta la serie '{titulo}' en la respuesta de REData")
    return valores[0][1]


def _porcentaje(parte: float, total: float) -> float:
    """Parte sobre total en porcentaje; NaN si el total es cero."""
    return parte / total * FACTOR_PORCENTAJE if total else math.nan


def _fecha_local(instante_iso: str) -> str:
    """Fecha local `AAAA-MM-DD` de un instante ISO 8601 con desfase horario de REData."""
    return instante_iso[:LONGITUD_FECHA]


def _configuracion() -> dict[str, Any]:
    """Configuración de la fuente en `config/fuentes/ree.yaml`."""
    return cargar_yaml(NOMBRE_CONFIG)


def _carpeta_fuente() -> Path:
    """Carpeta de bronze de REData."""
    return rutas.BRONZE / NOMBRE_FUENTE


def _carpeta_json() -> Path:
    """Carpeta con las respuestas JSON tal cual llegan."""
    return _carpeta_fuente() / SUBCARPETA_JSON


def main() -> None:
    """Punto de entrada: `uv run python -m p3_planificacion_cpd.ingesta.ree [--forzar]`."""
    parser = argparse.ArgumentParser(description="Descarga las series de Red Eléctrica (REData).")
    parser.add_argument("--forzar", action="store_true", help="vuelve a pedir todo el histórico")
    argumentos = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    carpeta = descargar(forzar=argumentos.forzar)
    LOGGER.info("Bronze de REE en %s", carpeta)


if __name__ == "__main__":
    main()
