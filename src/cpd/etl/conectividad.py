"""Conectividad digital de cada municipio: banda ancha y distancia al punto neutro (IXP) más cercano.

Un CPD necesita fibra de calidad en el municipio y estar cerca de un punto de intercambio de tráfico
para tener baja latencia con operadores y clientes. Fuentes abiertas y sin clave:

* **Cobertura de banda ancha** (Secretaría de Estado de Telecomunicaciones e Infraestructuras
  Digitales, informe anual): porcentaje de hogares de cada municipio con FTTH, con 100 Mbps y con
  1 Gbps en condiciones de máxima demanda, de junio de 2023 a 2025. Se usa el último año con dato.
* **PeeringDB** (``ix`` e ``ixfac``): puntos neutros de España. Cada IXP se sitúa en la media de
  las coordenadas de las instalaciones (``fac``) donde tiene presencia. PeeringDB da a los
  ESpanix de Barcelona y Madrid las coordenadas de Irueste (Guadalajara), a 66 km de Madrid y
  434 km de Barcelona, así que se corrigen a mano (``CORRECCIONES_IXP``).

La distancia es en línea recta (gran círculo) desde el centroide del municipio. Los ficheros
originales se guardan en ``data/raw/cobertura`` y ``data/raw/peeringdb`` y no se vuelven a descargar
(``fac_ES.json`` lo comparte con la tabla de centros de datos). Genera
``data/processed/conectividad_municipios.parquet`` con una fila por municipio de ``municipios.parquet``.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pandas as pd

from cpd import config
from cpd.etl.descargas import crear_sesion, descargar_fichero, guardar_meta
from cpd.etl.transporte import mas_cercano

log = logging.getLogger(__name__)

# --- Cobertura de banda ancha -------------------------------------------------------------------
URL_COBERTURA = (
    "https://digital.gob.es/content/dam/portal-mtdfp/avance-digital/"
    "telecomunicacion-e-infraestructuras-digitales/areas_interes/banda-ancha/cobertura/documents/"
    "Cobertura_BA_Espa%C3%B1a_2021-2025_MUN_PROV_CCAA_Nacional_datosgob_DEF.xlsx"
)
LICENCIA_COBERTURA = (
    "Datos abiertos de la Administración General del Estado (catálogo datos.gob.es); "
    "reutilización con cita de la fuente (Ley 37/2007)"
)
ARCHIVO_COBERTURA = "cobertura_ba_2021-2025_mun_prov_ccaa.xlsx"
#: Hoja con el porcentaje de hogares por municipio (la de viviendas llega solo a 2021).
HOJA_MUNICIPIOS = "Municipio_%hogar"
COLUMNA_CODIGO_FUENTE = "CMUN"
LONGITUD_CODIGO_INE = 5
#: Indicador de salida → prefijo de la cabecera en la hoja (minúsculas, espacios normalizados).
INDICADORES_COBERTURA = {
    "cobertura_ftth": "ftth",
    "cobertura_100mbps": "cob. 100mbps",
    "cobertura_1gbps": "cob. 1gbps",
}
#: El año sale del sufijo «(junio AAAA)» de cada cabecera.
PATRON_ANIO = re.compile(r"\(junio (\d{4})\)")
#: Los porcentajes llegan como fracción 0-1; se recortan a este rango por si hay valores espurios.
RANGO_COBERTURA = (0.0, 1.0)

# --- PeeringDB ------------------------------------------------------------------------------------
URL_PEERINGDB = "https://www.peeringdb.com/api"
PAIS_PEERINGDB = "ES"
LICENCIA_PEERINGDB = (
    "PeeringDB: uso permitido con atribución (ver política de uso aceptable de PeeringDB; "
    "los datos son de la comunidad)"
)
ARCHIVO_FAC = "fac_ES.json"
ARCHIVO_IX = "ix_ES.json"
ARCHIVO_IXFAC = "ixfac_ES.json"
CLAVE_DATOS = "data"
INDENTACION_JSON = 2

#: Correcciones de coordenadas: nombre exacto del IXP en PeeringDB → (lat, lon, fuente). Son el
#: centro de la ciudad (aproximación), no el local del IXP.
CORRECCIONES_IXP: dict[str, tuple[float, float, str]] = {
    "ESpanix Barcelona Lower LAN": (41.3874, 2.1686, "Plaça de Sant Jaume (Barcelona)"),
    "ESpanix Barcelona Upper LAN": (41.3874, 2.1686, "Plaça de Sant Jaume (Barcelona)"),
    "ESpanix Madrid Lower LAN": (40.4168, -3.7038, "Puerta del Sol (Madrid)"),
    "ESpanix Madrid Upper LAN": (40.4168, -3.7038, "Puerta del Sol (Madrid)"),
}

COLUMNAS_SALIDA = [
    "codigo_ine",
    "cobertura_ftth",
    "cobertura_100mbps",
    "cobertura_1gbps",
    "anio_cobertura",
    "dist_ixp_km",
    "ixp_cercano",
]


# ---------------------------------------------------------------------------
# Descarga
# ---------------------------------------------------------------------------
def descargar_cobertura(forzar: bool = False) -> Path:
    """Descarga el XLSX de cobertura a ``data/raw/cobertura`` si no está ya y devuelve su ruta."""
    carpeta = config.RAW_DIR / "cobertura"
    destino = carpeta / ARCHIVO_COBERTURA
    if destino.exists() and not forzar:
        return destino
    descargar_fichero(URL_COBERTURA, destino, forzar=forzar)
    guardar_meta(
        carpeta,
        fuente="cobertura",
        url=URL_COBERTURA,
        licencia=LICENCIA_COBERTURA,
        descripcion=(
            "Cobertura de banda ancha por municipio (% de hogares con FTTH, 100 Mbps y 1 Gbps en "
            "máxima demanda), junio de 2023 a 2025, tal como la publica el informe"
        ),
    )
    return destino


def _url_peeringdb(recurso: str, **parametros: Any) -> str:
    """URL de un recurso de la API de PeeringDB; sin parámetros filtra por país."""
    consulta = parametros or {"country": PAIS_PEERINGDB}
    return f"{URL_PEERINGDB}/{recurso}?{urlencode(consulta)}"


def _descargar_ixfac(ids_ix: list[int], destino: Path) -> Path:
    """Pide ``ixfac`` de cada IXP y guarda un único JSON ``{ix_id: respuesta}``."""
    respuestas: dict[str, Any] = {}
    with crear_sesion() as sesion:
        for ix_id in ids_ix:
            respuesta = sesion.get(_url_peeringdb("ixfac", ix_id=ix_id))
            respuesta.raise_for_status()
            cuerpo = respuesta.json()
            if not isinstance(cuerpo, dict) or CLAVE_DATOS not in cuerpo:
                raise ValueError(
                    f"Respuesta de PeeringDB sin clave '{CLAVE_DATOS}' para ix {ix_id}"
                )
            respuestas[str(ix_id)] = cuerpo
    destino.write_text(
        json.dumps(respuestas, ensure_ascii=False, indent=INDENTACION_JSON) + "\n", encoding="utf-8"
    )
    return destino


def descargar_peeringdb(forzar: bool = False) -> Path:
    """Descarga ``fac``, ``ix`` e ``ixfac`` de España a ``data/raw/peeringdb`` si faltan.

    ``fac_ES.json`` puede existir ya por la tabla de centros de datos: se reutiliza. Devuelve la
    carpeta de PeeringDB.
    """
    carpeta = config.RAW_DIR / "peeringdb"
    ruta_fac, ruta_ix, ruta_ixfac = (carpeta / n for n in (ARCHIVO_FAC, ARCHIVO_IX, ARCHIVO_IXFAC))
    if not forzar and all(r.exists() for r in (ruta_fac, ruta_ix, ruta_ixfac)):
        return carpeta
    descargar_fichero(_url_peeringdb("fac"), ruta_fac, forzar=False)
    descargar_fichero(_url_peeringdb("ix"), ruta_ix, forzar=forzar)
    ids_ix = [int(registro["id"]) for registro in _registros(ruta_ix)]
    _descargar_ixfac(ids_ix, ruta_ixfac)
    guardar_meta(
        carpeta,
        fuente="peeringdb",
        url=f"{_url_peeringdb('ix')} ; {URL_PEERINGDB}/ixfac?ix_id=<id>",
        licencia=LICENCIA_PEERINGDB,
        descripcion="Puntos neutros de Internet (IXP) de España y las instalaciones donde operan",
        filas=len(ids_ix),
    )
    return carpeta


def descargar(forzar: bool = False) -> None:
    """Descarga la cobertura y los IXP si no están en ``data/raw`` (idempotente)."""
    descargar_cobertura(forzar)
    descargar_peeringdb(forzar)


# ---------------------------------------------------------------------------
# Cobertura de banda ancha
# ---------------------------------------------------------------------------
def _columnas_por_anio(columnas: list[Any]) -> dict[int, dict[str, Any]]:
    """Agrupa las cabeceras de la hoja por año; solo se admiten los años con los tres indicadores."""
    por_anio: dict[int, dict[str, Any]] = {}
    for columna in columnas:
        normalizada = " ".join(str(columna).lower().split())
        coincidencia = PATRON_ANIO.search(normalizada)
        if coincidencia is None:
            continue
        for indicador, prefijo in INDICADORES_COBERTURA.items():
            if normalizada.startswith(prefijo):
                por_anio.setdefault(int(coincidencia.group(1)), {})[indicador] = columna
    completos = {a: c for a, c in por_anio.items() if set(c) == set(INDICADORES_COBERTURA)}
    if not completos:
        raise ValueError(f"Faltan los indicadores {sorted(INDICADORES_COBERTURA)} en la hoja")
    return completos


def cobertura_larga(hoja: pd.DataFrame) -> pd.DataFrame:
    """Pasa la hoja ancha (una columna por indicador y año) a formato largo.

    Devuelve ``codigo_ine | anio | cobertura_ftth | cobertura_100mbps | cobertura_1gbps``.
    """
    if COLUMNA_CODIGO_FUENTE not in hoja.columns:
        raise ValueError(f"La hoja no tiene la columna '{COLUMNA_CODIGO_FUENTE}'")
    codigos = hoja[COLUMNA_CODIGO_FUENTE].astype(str).str.strip().str.zfill(LONGITUD_CODIGO_INE)
    bloques = []
    for anio, columnas in sorted(_columnas_por_anio(list(hoja.columns)).items()):
        bloque = pd.DataFrame({"codigo_ine": codigos.to_numpy(), "anio": anio})
        for indicador, columna in columnas.items():
            bloque[indicador] = pd.to_numeric(hoja[columna], errors="coerce").to_numpy()
        bloques.append(bloque)
    return pd.concat(bloques, ignore_index=True)


def leer_cobertura(ruta_xlsx: Path) -> pd.DataFrame:
    """Lee la hoja municipal del XLSX y la devuelve en formato largo (ver :func:`cobertura_larga`)."""
    hoja = pd.read_excel(ruta_xlsx, sheet_name=HOJA_MUNICIPIOS, dtype={COLUMNA_CODIGO_FUENTE: str})
    return cobertura_larga(hoja)


def cobertura_ultimo_anio(larga: pd.DataFrame) -> pd.DataFrame:
    """Cobertura del último año con dato de cada municipio, recortada a [0, 1].

    Devuelve ``codigo_ine | anio_cobertura | cobertura_*``. Los años en que el municipio no tiene
    ningún indicador se ignoran, así que no se pierde un municipio por un 2025 vacío.
    """
    columnas = list(INDICADORES_COBERTURA)
    con_dato = larga.dropna(subset=columnas, how="all")
    ultimo = con_dato.sort_values("anio", kind="stable").groupby("codigo_ine").tail(1).copy()
    minimo, maximo = RANGO_COBERTURA
    ultimo[columnas] = ultimo[columnas].clip(lower=minimo, upper=maximo)
    return ultimo.rename(columns={"anio": "anio_cobertura"}).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Puntos neutros (IXP)
# ---------------------------------------------------------------------------
def _registros(ruta: Path) -> list[dict[str, Any]]:
    """Registros de un JSON de la API de PeeringDB (``{"data": [...]}`` o la lista sola)."""
    cuerpo = json.loads(ruta.read_text(encoding="utf-8"))
    registros = cuerpo.get(CLAVE_DATOS) if isinstance(cuerpo, dict) else cuerpo
    if not isinstance(registros, list):
        raise ValueError(f"{ruta.name} no tiene la forma esperada de la API de PeeringDB")
    return registros


def leer_ixp(ruta_ix: Path, ruta_ixfac: Path, ruta_fac: Path) -> pd.DataFrame:
    """IXP de España con su posición: ``ix_id | nombre | ciudad | lat | lon``.

    La posición es la media de las coordenadas de las instalaciones (``fac``) del IXP que las
    tienen; un IXP sin ninguna queda con ``lat`` y ``lon`` nulas.
    """
    coordenadas = pd.DataFrame(
        [(r["id"], r.get("latitude"), r.get("longitude")) for r in _registros(ruta_fac)],
        columns=["fac_id", "lat", "lon"],
    ).dropna()
    ixfac = json.loads(ruta_ixfac.read_text(encoding="utf-8"))
    filas = []
    for registro in _registros(ruta_ix):
        ids_fac = [r.get("fac_id") for r in ixfac.get(str(registro["id"]), {}).get(CLAVE_DATOS, [])]
        propias = coordenadas[coordenadas["fac_id"].isin(ids_fac)]
        filas.append(
            {
                "ix_id": registro["id"],
                "nombre": registro.get("name"),
                "ciudad": registro.get("city"),
                "lat": propias["lat"].mean() if not propias.empty else None,
                "lon": propias["lon"].mean() if not propias.empty else None,
            }
        )
    tabla = pd.DataFrame(filas, columns=["ix_id", "nombre", "ciudad", "lat", "lon"])
    return tabla.astype({"lat": float, "lon": float})


def corregir_ixp(ixp: pd.DataFrame) -> pd.DataFrame:
    """Sustituye las coordenadas de los IXP de ``CORRECCIONES_IXP`` (ESpanix de PeeringDB).

    Lanza ``ValueError`` si alguna corrección no tiene IXP con ese nombre: PeeringDB lo habría
    renombrado y la corrección quedaría sin aplicar en silencio.
    """
    desconocidos = sorted(set(CORRECCIONES_IXP) - set(ixp["nombre"]))
    if desconocidos:
        raise ValueError(f"Correcciones de IXP sin fila en PeeringDB: {', '.join(desconocidos)}")
    corregida = ixp.copy()
    for nombre, (lat, lon, _fuente) in CORRECCIONES_IXP.items():
        filas = corregida["nombre"] == nombre
        corregida.loc[filas, ["lat", "lon"]] = (lat, lon)
        log.info("IXP corregido: %s → (%.4f, %.4f)", nombre, lat, lon)
    return corregida


def distancia_a_ixp(municipios: pd.DataFrame, ixp: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Distancia (km) y nombre del IXP con coordenadas más cercano a cada municipio."""
    con_coordenadas = ixp.dropna(subset=["lat", "lon"]).reset_index(drop=True)
    distancia, indice = mas_cercano(municipios, con_coordenadas)
    nombres = con_coordenadas["nombre"].iloc[indice].to_numpy()
    return pd.Series(distancia, index=municipios.index), pd.Series(nombres, index=municipios.index)


# ---------------------------------------------------------------------------
# Tabla final
# ---------------------------------------------------------------------------
def calcular(municipios: pd.DataFrame, cobertura: pd.DataFrame, ixp: pd.DataFrame) -> pd.DataFrame:
    """Une la cobertura del último año y la distancia al IXP para cada municipio.

    ``municipios`` lleva ``codigo_ine``, ``lat`` y ``lon``; ``cobertura`` es el resultado de
    :func:`cobertura_ultimo_anio`; ``ixp``, el de :func:`leer_ixp` (ya corregido). Los municipios
    sin cobertura quedan con NaN.
    """
    distancia, nombre = distancia_a_ixp(municipios, ixp)
    base = pd.DataFrame(
        {"codigo_ine": municipios["codigo_ine"].to_numpy(), "dist_ixp_km": distancia.to_numpy()}
    )
    base["ixp_cercano"] = nombre.to_numpy()
    tabla = base.merge(cobertura, on="codigo_ine", how="left", validate="one_to_one")
    tabla["anio_cobertura"] = tabla["anio_cobertura"].astype("Int64")
    return tabla[COLUMNAS_SALIDA]


@dataclass
class ResumenConectividad:
    municipios: int
    sin_cobertura: int
    anio_cobertura: int
    codigos_fuera_de_municipios: int
    ixp: int
    ixp_sin_coordenadas: int
    mediana_dist_ixp_km: float
    mediana_cobertura_ftth: float


def ejecutar() -> ResumenConectividad:
    """Descarga (si hace falta), calcula y guarda ``data/processed/conectividad_municipios.parquet``.

    Necesita ``data/processed/municipios.parquet``.
    """
    config.asegurar_directorios()
    descargar()
    municipios = pd.read_parquet(config.PROCESSED_DIR / "municipios.parquet")
    larga = leer_cobertura(config.RAW_DIR / "cobertura" / ARCHIVO_COBERTURA)
    cobertura = cobertura_ultimo_anio(larga)
    carpeta = config.RAW_DIR / "peeringdb"
    ixp = corregir_ixp(
        leer_ixp(carpeta / ARCHIVO_IX, carpeta / ARCHIVO_IXFAC, carpeta / ARCHIVO_FAC)
    )
    tabla = calcular(municipios, cobertura, ixp)
    tabla.to_parquet(config.PROCESSED_DIR / "conectividad_municipios.parquet", index=False)
    fuera = len(set(cobertura["codigo_ine"]) - set(municipios["codigo_ine"]))
    if fuera:
        log.warning("%d códigos de la cobertura no están en municipios.parquet", fuera)
    return ResumenConectividad(
        municipios=len(tabla),
        sin_cobertura=int(tabla["cobertura_ftth"].isna().sum()),
        anio_cobertura=int(tabla["anio_cobertura"].max()),
        codigos_fuera_de_municipios=fuera,
        ixp=len(ixp),
        ixp_sin_coordenadas=int(ixp["lat"].isna().sum()),
        mediana_dist_ixp_km=round(float(tabla["dist_ixp_km"].median()), 1),
        mediana_cobertura_ftth=round(float(tabla["cobertura_ftth"].median()), 3),
    )
