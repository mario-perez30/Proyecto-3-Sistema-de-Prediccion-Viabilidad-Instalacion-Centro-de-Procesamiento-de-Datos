"""Talento y costes locales: salario y estudios por CCAA, precio del suelo por provincia y del agua.

Cuatro fuentes oficiales y abiertas, sin clave:

* **INE, Encuesta Anual de Estructura Salarial** (tabla 28191): salario medio anual por comunidad,
  ambos sexos. No publica Ceuta ni Melilla: se imputan con la media nacional ponderada por la
  población de las comunidades con dato (``salario_medio_imputado``).
* **INE, Encuesta de Población Activa** (tabla 66018): % de población de 16 y más años con
  educación superior, por comunidad (proxy de la disponibilidad de personal cualificado).
* **INE, coste unitario del agua suministrada** (tabla 74959, €/m³): solo hay un valor nacional.
  Se usa como aproximación del precio del agua de cualquier municipio (no hay precio local).
* **MIVAU, precio medio del m² de suelo urbano por provincia** (Boletín Estadístico, series
  trimestrales): media de los cuatro trimestres del último año completo. No hay fuente abierta del
  suelo industrial. Ceuta y Melilla no tienen dato: toman el de la provincia más cercana (distancia
  entre centroides de sus municipios) y se marcan con ``precio_suelo_imputado``.

Las respuestas originales se guardan en ``data/raw/ine`` y ``data/raw/suelo_precio`` y no se
vuelven a descargar. La población de cada comunidad y los centroides provinciales salen de
``municipios.parquet``. Genera en ``data/processed``: ``socioeconomia_ccaa.parquet``,
``precio_suelo_provincia.parquet`` y ``precio_agua.parquet``.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from cpd import config
from cpd.etl.descargas import descargar_fichero, guardar_meta
from cpd.etl.municipios import CCAA_INE
from cpd.etl.transporte import mas_cercano

log = logging.getLogger(__name__)

# --- INE ------------------------------------------------------------------------------------------
API_INE = "https://servicios.ine.es/wstempus/js/ES"
#: Último periodo publicado de la tabla, con los códigos INE de cada categoría (``tip=M``).
CONSULTA_INE = "nult=1&tip=M"
LICENCIA_INE = "Reutilización libre citando la fuente: Instituto Nacional de Estadística (INE)"
TABLA_SALARIO = 28191
TABLA_EDUCACION = 66018
TABLA_AGUA = 74959
#: Variable «comunidad autónoma» en las series de salario y educación.
VARIABLE_CCAA = 70
ETIQUETAS_SALARIO = ("Ambos sexos", "Media")
ETIQUETAS_EDUCACION = ("Ambos sexos", "Educación superior")
ETIQUETAS_AGUA = ("Coste unitario por agua suministrada",)

# --- MIVAU ------------------------------------------------------------------------------------------
URL_SUELO_OFICIAL = "https://apps.fomento.gob.es/BoletinOnline2/sedal/36400500.XLS"
#: El servidor oficial responde a menudo 503 y bloquea clientes automáticos: copia de la Wayback
#: Machine (captura de 2024-09-10, la última disponible; llega al primer trimestre de 2024).
URL_SUELO_RESPALDO = (
    "https://web.archive.org/web/20240910232623id_/"
    "https://apps.fomento.gob.es/BoletinOnline2/sedal/36400500.XLS"
)
LICENCIA_SUELO = (
    "Reutilización de información del sector público, citando la fuente: "
    "Ministerio de Vivienda y Agenda Urbana"
)
ARCHIVO_SUELO = "precio_suelo_urbano_provincias.xls"
# Distribución del xls (índices desde 0).
HOJA_SUELO = 0
FILA_ANIOS = 10  # celdas «Año 2004», «Año 2005»... una cada 4 columnas
FILA_TRIMESTRES = 12  # etiquetas «1º»..«4º»; solo existen en los trimestres publicados
PRIMERA_FILA_DATOS = 13
COLUMNA_NOMBRE = 1
TRIMESTRES_POR_ANIO = 4
#: Mínimo de trimestres con valor numérico para dar un precio anual a una provincia (los demás
#: aparecen como «n.s.» o «.» por secreto estadístico).
TRIMESTRES_MINIMOS_VALIDOS = 2
DECIMALES_PRECIO = 2
PATRON_ANIO_SUELO = re.compile(r"A.o\s*(\d{4})")
#: Nombre de la fila (sin tildes ni mayúsculas) → código INE de provincia. Lo que no está aquí
#: (total nacional, cabeceras de comunidad, «Ceuta y Melilla» agregadas) se descarta.
PROVINCIAS_MIVAU: dict[str, str] = {
    "almeria": "04", "cadiz": "11", "cordoba": "14", "granada": "18", "huelva": "21",
    "jaen": "23", "malaga": "29", "sevilla": "41", "huesca": "22", "teruel": "44",
    "zaragoza": "50", "asturias (principado de )": "33", "balears (illes)": "07",
    "palmas (las)": "35", "santa cruz de tenerife": "38", "cantabria": "39", "avila": "05",
    "burgos": "09", "leon": "24", "palencia": "34", "salamanca": "37", "segovia": "40",
    "soria": "42", "valladolid": "47", "zamora": "49", "albacete": "02", "ciudad real": "13",
    "cuenca": "16", "guadalajara": "19", "toledo": "45", "barcelona": "08", "girona": "17",
    "lleida": "25", "tarragona": "43", "alicante/alacant": "03", "castellon/castello": "12",
    "valencia/valencia": "46", "badajoz": "06", "caceres": "10", "coruna (a)": "15",
    "lugo": "27", "ourense": "32", "pontevedra": "36", "madrid (comunidad de)": "28",
    "murcia (region de)": "30", "navarra (comunidad foral de)": "31",
    "alava": "01", "guipuzcoa": "20", "vizcaya": "48", "rioja (la)": "26",
}  # fmt: skip

COLUMNAS_SOCIOECONOMIA = [
    "codigo_ccaa",
    "salario_medio_eur",
    "salario_medio_imputado",
    "pct_estudios_superiores",
]
COLUMNAS_SUELO_PROVINCIA = [
    "cpro",
    "provincia",
    "precio_suelo_urbano_eur_m2",
    "precio_suelo_imputado",
]


# ---------------------------------------------------------------------------
# Descarga
# ---------------------------------------------------------------------------
def ruta_tabla_ine(tabla: int) -> Path:
    """Fichero JSON de una tabla del INE en la zona bruta."""
    return config.RAW_DIR / "ine" / f"tabla_{tabla}_ultimo.json"


def descargar_ine(forzar: bool = False) -> Path:
    """Descarga las tablas de salario, educación y agua del INE a ``data/raw/ine`` si faltan."""
    carpeta = config.RAW_DIR / "ine"
    urls = []
    for tabla in (TABLA_SALARIO, TABLA_EDUCACION, TABLA_AGUA):
        url = f"{API_INE}/DATOS_TABLA/{tabla}?{CONSULTA_INE}"
        descargar_fichero(url, ruta_tabla_ine(tabla), forzar=forzar)
        urls.append(url)
    if forzar or not (carpeta / "_meta.json").exists():
        guardar_meta(
            carpeta,
            fuente="INE",
            url=" ; ".join(urls),
            licencia=LICENCIA_INE,
            descripcion=(
                "Salario medio anual por CCAA (EAES), población con educación superior por CCAA "
                "(EPA) y coste unitario del agua (€/m³, nacional); último periodo publicado"
            ),
        )
    return carpeta


def descargar_suelo(forzar: bool = False) -> Path:
    """Descarga el xls del MIVAU a ``data/raw/suelo_precio``: URL oficial y, si falla, el respaldo."""
    carpeta = config.RAW_DIR / "suelo_precio"
    destino = carpeta / ARCHIVO_SUELO
    if destino.exists() and not forzar:
        return destino
    try:
        url = URL_SUELO_OFICIAL
        descargar_fichero(url, destino, forzar=forzar)
    except requests.RequestException as error:
        log.warning("URL oficial del suelo no disponible (%s); se usa la copia de respaldo", error)
        url = URL_SUELO_RESPALDO
        descargar_fichero(url, destino, forzar=True)
    guardar_meta(
        carpeta,
        fuente="MIVAU",
        url=url,
        licencia=LICENCIA_SUELO,
        descripcion="Precio medio del m² de suelo urbano (€) por provincia, series trimestrales",
    )
    return destino


def descargar(forzar: bool = False) -> None:
    """Descarga las fuentes que falten en ``data/raw`` (idempotente)."""
    descargar_ine(forzar)
    descargar_suelo(forzar)


# ---------------------------------------------------------------------------
# INE: salario, educación y agua
# ---------------------------------------------------------------------------
def leer_series_ine(ruta: Path) -> list[dict[str, Any]]:
    """Series de un JSON de tabla del INE; falla si la API devolvió un mensaje en vez de series."""
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    if isinstance(contenido, list) and contenido:
        return contenido
    mensaje = contenido.get("status", "") if isinstance(contenido, dict) else ""
    raise ValueError(f"{ruta.name} no contiene series del INE. Mensaje de la API: '{mensaje}'")


def _categorias(serie: dict[str, Any]) -> dict[int, tuple[str, str]]:
    """Variable → (código, nombre) de la categoría de la serie según sus metadatos."""
    return {m["FK_Variable"]: (m["Codigo"], m["Nombre"]) for m in serie["MetaData"]}


def _observaciones(serie: dict[str, Any]) -> list[tuple[int, float]]:
    """Pares (año, valor) de la serie, sin los valores secretos o vacíos."""
    return [
        (int(dato["Anyo"]), float(dato["Valor"]))
        for dato in serie["Data"]
        if not dato.get("Secreto", False) and dato["Valor"] is not None
    ]


def _tiene_etiquetas(serie: dict[str, Any], etiquetas: tuple[str, ...]) -> bool:
    """Indica si la serie tiene una categoría con cada uno de los nombres pedidos."""
    nombres = {nombre for _codigo, nombre in _categorias(serie).values()}
    return set(etiquetas) <= nombres


def indicador_por_ccaa(series: list[dict[str, Any]], etiquetas: tuple[str, ...]) -> pd.DataFrame:
    """Valor de cada comunidad autónoma y año: ``codigo_ccaa | anio | valor``.

    Se toman las series con todas las ``etiquetas`` y una categoría de la variable «comunidad
    autónoma»; el código INE (1-19) se pasa al código de letras de ``municipios``.
    """
    filas = []
    for serie in series:
        codigo, _nombre = _categorias(serie).get(VARIABLE_CCAA, ("", ""))
        if (
            not codigo.isdigit()
            or int(codigo) not in CCAA_INE
            or not _tiene_etiquetas(serie, etiquetas)
        ):
            continue
        letras = CCAA_INE[int(codigo)][0]
        filas += [(letras, anio, valor) for anio, valor in _observaciones(serie)]
    return pd.DataFrame(filas, columns=["codigo_ccaa", "anio", "valor"])


def precio_agua_nacional(series: list[dict[str, Any]]) -> pd.DataFrame:
    """Coste unitario del agua (€/m³) de España: ``anio | precio_agua_eur_m3`` (año más reciente)."""
    filas = [
        (anio, valor)
        for serie in series
        if _tiene_etiquetas(serie, ETIQUETAS_AGUA)
        for anio, valor in _observaciones(serie)
    ]
    if not filas:
        raise ValueError("El INE no trae el coste unitario del agua suministrada")
    tabla = pd.DataFrame(filas, columns=["anio", "precio_agua_eur_m3"])
    return tabla.sort_values("anio").tail(1).reset_index(drop=True)


def _ultimo_por_ccaa(tabla: pd.DataFrame) -> pd.Series:
    """Valor del año más reciente de cada comunidad (índice ``codigo_ccaa``)."""
    ultimo = tabla.sort_values("anio", kind="stable").groupby("codigo_ccaa").tail(1)
    return ultimo.set_index("codigo_ccaa")["valor"]


def talento_por_ccaa(
    salario: pd.DataFrame, educacion: pd.DataFrame, poblacion_ccaa: pd.Series
) -> pd.DataFrame:
    """Salario medio y % de estudios superiores de las 19 comunidades.

    Las comunidades sin salario (Ceuta y Melilla) reciben la media de las demás ponderada por su
    población (``poblacion_ccaa``, índice ``codigo_ccaa``) y ``salario_medio_imputado = True``.
    """
    con_salario = _ultimo_por_ccaa(salario)
    media_nacional = float(
        np.average(con_salario, weights=poblacion_ccaa.reindex(con_salario.index))
    )
    tabla = pd.DataFrame({"codigo_ccaa": [codigo for codigo, _nombre in CCAA_INE.values()]})
    tabla["salario_medio_eur"] = tabla["codigo_ccaa"].map(con_salario)
    tabla["salario_medio_imputado"] = tabla["salario_medio_eur"].isna()
    tabla["salario_medio_eur"] = tabla["salario_medio_eur"].fillna(media_nacional)
    estudios = _ultimo_por_ccaa(educacion)
    tabla["pct_estudios_superiores"] = tabla["codigo_ccaa"].map(estudios)
    return tabla[COLUMNAS_SOCIOECONOMIA]


# ---------------------------------------------------------------------------
# MIVAU: precio del suelo
# ---------------------------------------------------------------------------
def leer_filas_xls(ruta: Path, hoja: int = HOJA_SUELO) -> list[list[Any]]:
    """Lee una hoja de un xls (formato antiguo, con ``xlrd``) como lista de filas."""
    import xlrd  # noqa: PLC0415  (solo hace falta para este fichero)

    pagina = xlrd.open_workbook(str(ruta)).sheet_by_index(hoja)
    return [pagina.row_values(i) for i in range(pagina.nrows)]


def normalizar_nombre(texto: str) -> str:
    """Minúsculas, sin tildes ni espacios sobrantes: clave para buscar la provincia."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return sin_tildes.strip().lower()


def _columnas_ultimo_anio_completo(filas: list[list[Any]]) -> tuple[int, list[int]]:
    """Año más reciente con todos sus trimestres publicados y las columnas de esos trimestres."""
    etiquetas = filas[FILA_TRIMESTRES]
    completos: dict[int, list[int]] = {}
    for columna, valor in enumerate(filas[FILA_ANIOS]):
        coincidencia = PATRON_ANIO_SUELO.search(str(valor))
        if not coincidencia:
            continue
        rango = range(columna, columna + TRIMESTRES_POR_ANIO)
        publicadas = [c for c in rango if c < len(etiquetas) and str(etiquetas[c]).strip()]
        if len(publicadas) == TRIMESTRES_POR_ANIO:
            completos[int(coincidencia.group(1))] = publicadas
    if not completos:
        raise ValueError("El xls de suelo no tiene ningún año completo en la fila de cabecera")
    anio = max(completos)
    return anio, completos[anio]


def _media_trimestres(fila: list[Any], columnas: list[int]) -> float | None:
    """Media de los trimestres numéricos de la fila; None si hay menos de los mínimos válidos."""
    valores = [float(fila[c]) for c in columnas if isinstance(fila[c], int | float)]
    if len(valores) < TRIMESTRES_MINIMOS_VALIDOS:
        return None
    return round(sum(valores) / len(valores), DECIMALES_PRECIO)


def precios_suelo_xls(filas: list[list[Any]]) -> tuple[pd.DataFrame, int]:
    """Precio del suelo urbano (€/m²) por provincia del último año completo del xls.

    Devuelve ``cpro | precio_suelo_urbano_eur_m2`` y el año. Descarta las filas que no son
    provincia (total nacional, cabeceras de comunidad) y las provincias con pocos trimestres.
    """
    anio, columnas = _columnas_ultimo_anio_completo(filas)
    resultado = []
    for fila in filas[PRIMERA_FILA_DATOS:]:
        codigo = PROVINCIAS_MIVAU.get(normalizar_nombre(str(fila[COLUMNA_NOMBRE])))
        precio = _media_trimestres(fila, columnas)
        if codigo is not None and precio is not None:
            resultado.append({"cpro": codigo, "precio_suelo_urbano_eur_m2": precio})
    if not resultado:
        raise ValueError("El xls de suelo no contiene ninguna provincia reconocible")
    return pd.DataFrame(resultado), anio


def precio_suelo_por_provincia(precios: pd.DataFrame, municipios: pd.DataFrame) -> pd.DataFrame:
    """Precio del suelo de todas las provincias; las que no tienen dato toman el de la más cercana.

    ``precios`` es el resultado de :func:`precios_suelo_xls`; ``municipios`` lleva ``cpro``,
    ``provincia``, ``lat`` y ``lon``. La cercanía es la distancia entre centroides (media de las
    coordenadas de los municipios de cada provincia).
    """
    provincias = (
        municipios.groupby("cpro")
        .agg(provincia=("provincia", "first"), lat=("lat", "mean"), lon=("lon", "mean"))
        .reset_index()
    )
    con_dato = provincias["cpro"].isin(precios["cpro"])
    por_cpro = precios.set_index("cpro")["precio_suelo_urbano_eur_m2"]
    provincias["precio_suelo_urbano_eur_m2"] = provincias["cpro"].map(por_cpro)
    provincias["precio_suelo_imputado"] = ~con_dato
    if (~con_dato).any() and con_dato.any():
        sin_dato = provincias[~con_dato].reset_index(drop=True)
        vecinas = provincias[con_dato].reset_index(drop=True)
        _distancia, indice = mas_cercano(sin_dato, vecinas)
        provincias.loc[~con_dato, "precio_suelo_urbano_eur_m2"] = (
            vecinas["precio_suelo_urbano_eur_m2"].iloc[indice].to_numpy()
        )
    return provincias[COLUMNAS_SUELO_PROVINCIA]


# ---------------------------------------------------------------------------
# Ejecución
# ---------------------------------------------------------------------------
@dataclass
class ResumenSocioeconomia:
    ccaa: int
    ccaa_salario_imputado: int
    anio_salario: int
    anio_estudios: int
    provincias: int
    provincias_suelo_imputado: int
    anio_suelo: int
    anio_agua: int
    precio_agua_eur_m3: float


def ejecutar() -> ResumenSocioeconomia:
    """Descarga (si hace falta), calcula y guarda las tres tablas de ``data/processed``.

    Necesita ``data/processed/municipios.parquet``.
    """
    config.asegurar_directorios()
    descargar()
    municipios = pd.read_parquet(config.PROCESSED_DIR / "municipios.parquet")
    salario = indicador_por_ccaa(leer_series_ine(ruta_tabla_ine(TABLA_SALARIO)), ETIQUETAS_SALARIO)
    educacion = indicador_por_ccaa(
        leer_series_ine(ruta_tabla_ine(TABLA_EDUCACION)), ETIQUETAS_EDUCACION
    )
    poblacion_ccaa = municipios.groupby("codigo_ccaa")["poblacion"].sum()
    ccaa = talento_por_ccaa(salario, educacion, poblacion_ccaa)
    precios, anio_suelo = precios_suelo_xls(
        leer_filas_xls(config.RAW_DIR / "suelo_precio" / ARCHIVO_SUELO)
    )
    suelo = precio_suelo_por_provincia(precios, municipios)
    agua = precio_agua_nacional(leer_series_ine(ruta_tabla_ine(TABLA_AGUA)))
    ccaa.to_parquet(config.PROCESSED_DIR / "socioeconomia_ccaa.parquet", index=False)
    suelo.to_parquet(config.PROCESSED_DIR / "precio_suelo_provincia.parquet", index=False)
    agua.to_parquet(config.PROCESSED_DIR / "precio_agua.parquet", index=False)
    return ResumenSocioeconomia(
        ccaa=len(ccaa),
        ccaa_salario_imputado=int(ccaa["salario_medio_imputado"].sum()),
        anio_salario=int(salario["anio"].max()),
        anio_estudios=int(educacion["anio"].max()),
        provincias=len(suelo),
        provincias_suelo_imputado=int(suelo["precio_suelo_imputado"].sum()),
        anio_suelo=anio_suelo,
        anio_agua=int(agua["anio"].iloc[0]),
        precio_agua_eur_m3=float(agua["precio_agua_eur_m3"].iloc[0]),
    )
