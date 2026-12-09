"""Demografía, renta y paro de cada municipio (INE y SEPE).

El enunciado pide, entre los indicadores socioeconómicos, la **renta**, la **tasa de paro** y
el **envejecimiento** de la población: dicen si hay mano de obra disponible y si la zona gana
o pierde actividad. Hasta ahora solo había salario y estudios por comunidad.

Fuentes:

* **Atlas de Distribución de Renta de los Hogares** (INE, ADRH), tablas nacionales con todos
  los municipios, distritos y secciones censales:

  * 30832 «Indicadores demográficos»: edad media, % de menores de 18 años y % de 65 o más.
  * 30824 «Indicadores de renta media»: renta neta media por persona (€).

  Los CSV completos pesan ~400 MB cada uno; al descargarlos se guardan solo las filas de nivel
  municipal (sin distrito ni sección), que son las que se usan (~30 MB).

* **Paro registrado por municipios** (SEPE, datos abiertos): demandantes parados de cada mes.
  Se usa la media de los 12 meses del último año completo. Para tener una tasa comparable entre
  municipios se divide por la población de 18 a 64 años del ADRH (no hay población activa
  municipal): es un **indicador de paro registrado**, no la tasa de paro de la EPA.

Genera ``data/processed/demografia_municipios.parquet`` (una fila por ``codigo_ine``).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from cpd import config
from cpd.etl.descargas import SUFIJO_TEMPORAL, crear_sesion, guardar_meta

log = logging.getLogger(__name__)

URL_ADRH = "https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/{tabla}.csv"
TABLA_DEMOGRAFIA = 30832
TABLA_RENTA = 30824
URL_PARO = (
    "https://sede.sepe.gob.es/es/portaltrabaja/resources/sede/datos_abiertos/datos/"
    "Paro_por_municipios_{anio}_csv.csv"
)
#: Último año completo de paro registrado (12 meses publicados).
ANIO_PARO = 2025
LICENCIA_INE = "Reutilización libre citando la fuente: Instituto Nacional de Estadística (INE)"
LICENCIA_SEPE = "Datos abiertos del SEPE: reutilización libre citando la fuente"
#: En el paro, los municipios con menos de 5 parados aparecen como «<5»; se toma el punto medio.
VALOR_MENOS_DE_5 = 2.5
PORCENTAJE = 100.0

#: Indicador del ADRH → columna de salida.
INDICADORES_ADRH: dict[str, str] = {
    "Edad media de la población": "edad_media",
    "Porcentaje de población menor de 18 años": "pct_menor_18",
    "Porcentaje de población de 65 y más años": "pct_65_mas",
    "Población": "poblacion_adrh",
    "Renta neta media por persona": "renta_neta_persona_eur",
}
COLUMNAS_SALIDA = [
    "codigo_ine",
    "edad_media",
    "pct_menor_18",
    "pct_65_mas",
    "renta_neta_persona_eur",
    "paro_registrado",
    "paro_registrado_pct",
]


def _es_fila_municipal(linea: str) -> bool:
    """En el ADRH, una fila municipal tiene vacíos los campos de distrito y sección."""
    campos = linea.split(";")
    return len(campos) > 3 and campos[1] == "" and campos[2] == ""


def descargar_adrh_municipal(tabla: int, destino: Path, *, forzar: bool = False) -> Path:
    """Descarga el CSV del ADRH guardando solo la cabecera y las filas municipales."""
    if destino.exists() and not forzar:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + SUFIJO_TEMPORAL)
    url = URL_ADRH.format(tabla=tabla)
    try:
        with crear_sesion(timeout_s=600) as sesion, sesion.get(url, stream=True) as respuesta:
            respuesta.raise_for_status()
            respuesta.encoding = "utf-8-sig"
            with temporal.open("w", encoding="utf-8", newline="\n") as fichero:
                for numero, linea in enumerate(respuesta.iter_lines(decode_unicode=True)):
                    if numero == 0 or _es_fila_municipal(linea):
                        fichero.write(linea + "\n")
        temporal.replace(destino)
    except BaseException:
        temporal.unlink(missing_ok=True)
        raise
    return destino


def _numero_es(valor: pd.Series) -> pd.Series:
    """Números del INE con punto de miles y coma decimal («3.414.246», «40,8»)."""
    texto = valor.astype("string").str.strip().str.replace(".", "", regex=False)
    numero = pd.to_numeric(texto.str.replace(",", ".", regex=False), errors="coerce")
    return numero.astype("float64")  # sin el Float64 nullable de pandas: NaN como el resto


def leer_adrh(ruta: Path) -> pd.DataFrame:
    """Último año con dato de cada indicador conocido del ADRH, una fila por municipio."""
    tabla = pd.read_csv(ruta, sep=";", dtype=str, encoding="utf-8-sig", keep_default_na=False)
    tabla.columns = ["municipio", "distrito", "seccion", "indicador", "periodo", "total"]
    tabla = tabla[tabla["indicador"].isin(INDICADORES_ADRH)].assign(
        codigo_ine=lambda t: t["municipio"].str[:5],
        periodo=lambda t: pd.to_numeric(t["periodo"], errors="coerce"),
        valor=lambda t: _numero_es(t["total"]),
    )
    tabla = tabla.dropna(subset=["valor", "periodo"]).sort_values("periodo")
    ultimo = tabla.groupby(["codigo_ine", "indicador"])["valor"].last().unstack("indicador")
    return ultimo.rename(columns=INDICADORES_ADRH).reset_index().rename_axis(columns=None)


def leer_paro(ruta: Path) -> pd.DataFrame:
    """Paro registrado medio de los meses publicados, por municipio (SEPE)."""
    tabla = pd.read_csv(ruta, sep=";", dtype=str, encoding="latin-1", skiprows=1)
    tabla.columns = [c.strip() for c in tabla.columns]
    total = tabla["total Paro Registrado"].str.strip()
    parados = pd.to_numeric(total.replace("<5", str(VALOR_MENOS_DE_5)), errors="coerce")
    datos = pd.DataFrame(
        {"codigo_ine": tabla["Codigo Municipio"].str.strip().str.zfill(5), "paro": parados}
    ).dropna()
    return datos.groupby("codigo_ine")["paro"].mean().rename("paro_registrado").reset_index()


def combinar(demografia: pd.DataFrame, renta: pd.DataFrame, paro: pd.DataFrame) -> pd.DataFrame:
    """Une las tres fuentes y calcula el paro registrado sobre la población de 18 a 64 años."""
    tabla = demografia.merge(renta, on="codigo_ine", how="outer", suffixes=("", "_renta"))
    tabla = tabla.merge(paro, on="codigo_ine", how="left")
    edad_activa = (
        tabla["poblacion_adrh"]
        * (PORCENTAJE - tabla["pct_menor_18"] - tabla["pct_65_mas"])
        / PORCENTAJE
    )
    tabla["paro_registrado_pct"] = (
        PORCENTAJE * tabla["paro_registrado"] / edad_activa.where(edad_activa > 0)
    )
    for columna in COLUMNAS_SALIDA:
        if columna not in tabla:
            tabla[columna] = np.nan
    return tabla[COLUMNAS_SALIDA].sort_values("codigo_ine").reset_index(drop=True)


def descargar(forzar: bool = False) -> tuple[Path, Path, Path]:
    """Descarga las tres fuentes a ``data/raw`` si faltan y guarda su ``_meta.json``."""
    carpeta_ine = config.RAW_DIR / "ine_adrh"
    demografia = descargar_adrh_municipal(
        TABLA_DEMOGRAFIA, carpeta_ine / f"adrh_{TABLA_DEMOGRAFIA}_municipios.csv", forzar=forzar
    )
    renta = descargar_adrh_municipal(
        TABLA_RENTA, carpeta_ine / f"adrh_{TABLA_RENTA}_municipios.csv", forzar=forzar
    )
    guardar_meta(
        carpeta_ine,
        fuente="INE, Atlas de Distribución de Renta de los Hogares",
        url=" ; ".join(URL_ADRH.format(tabla=t) for t in (TABLA_DEMOGRAFIA, TABLA_RENTA)),
        licencia=LICENCIA_INE,
        descripcion="Indicadores demográficos y de renta media; solo las filas municipales",
    )
    carpeta_sepe = config.RAW_DIR / "sepe"
    url_paro = URL_PARO.format(anio=ANIO_PARO)
    ruta_paro = carpeta_sepe / f"paro_municipios_{ANIO_PARO}.csv"
    if forzar or not ruta_paro.exists():
        from cpd.etl.descargas import descargar_fichero

        descargar_fichero(url_paro, ruta_paro, forzar=forzar)
        guardar_meta(
            carpeta_sepe,
            fuente="SEPE",
            url=url_paro,
            licencia=LICENCIA_SEPE,
            descripcion=f"Paro registrado por municipio y mes de {ANIO_PARO}",
        )
    return demografia, renta, ruta_paro


@dataclass
class ResumenDemografia:
    municipios: int
    sin_renta: int
    sin_paro: int
    paro_registrado_pct_mediana: float


def ejecutar(forzar: bool = False) -> ResumenDemografia:
    """Descarga, combina y guarda la demografía municipal."""
    config.asegurar_directorios()
    ruta_demografia, ruta_renta, ruta_paro = descargar(forzar)
    tabla = combinar(leer_adrh(ruta_demografia), leer_adrh(ruta_renta), leer_paro(ruta_paro))
    ruta_municipios = config.PROCESSED_DIR / "municipios.parquet"
    if ruta_municipios.exists():  # el ADRH conserva municipios ya fusionados o suprimidos
        vigentes = pd.read_parquet(ruta_municipios, columns=["codigo_ine"])["codigo_ine"]
        tabla = tabla[tabla["codigo_ine"].isin(vigentes)].reset_index(drop=True)
    tabla.to_parquet(config.PROCESSED_DIR / "demografia_municipios.parquet", index=False)
    return ResumenDemografia(
        municipios=len(tabla),
        sin_renta=int(tabla["renta_neta_persona_eur"].isna().sum()),
        sin_paro=int(tabla["paro_registrado"].isna().sum()),
        paro_registrado_pct_mediana=round(float(tabla["paro_registrado_pct"].median()), 1),
    )
