"""Riesgo de inundación de cada municipio (SNCZI, MITECO).

El enunciado pide valorar el **riesgo ambiental**; para un CPD, una inundación es de los
peores: para la actividad y daña equipos muy caros. El Sistema Nacional de Cartografía de Zonas
Inundables (SNCZI) publica las **láminas de inundación** para un periodo de retorno de 100 años
(probabilidad media, la que usa la normativa de usos del suelo) en las Áreas de Riesgo
Potencial Significativo de Inundación (ARPSI).

Indicador: ``pct_inundable_t100``, % de la superficie del municipio dentro de la lámina de
T = 100 años. Un 0 significa que no hay zona inundable **cartografiada**: el SNCZI solo cubre
las ARPSI, así que no garantiza que no haya riesgo.

La descarga de MITECO pide resolver un CAPTCHA, así que no se puede automatizar: hay que bajar
a mano los ZIP de https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/zi-lamina.html
(«Láminas Q100», península y Baleares y Canarias) y dejarlos en ``data/raw/snczi``. Si no están,
el indicador queda pendiente y la ficha no lo muestra.

Genera ``data/processed/inundacion_municipios.parquet``.
"""

from __future__ import annotations

import logging
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from cpd import config

log = logging.getLogger(__name__)

URL_DESCARGA = "https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/agua/zi-lamina.html"
#: ZIP de las láminas de T = 100 años y los códigos de provincia que cubre cada uno.
FICHEROS_LAMINAS: dict[str, tuple[str, ...] | None] = {
    "laminasPB-q100.zip": None,  # península y Baleares: todo menos Canarias
    "laminasCanarias-q100.zip": ("35", "38"),
}
PROVINCIAS_CANARIAS = ("35", "38")
COLUMNA = "pct_inundable_t100"
LICENCIA = "MITECO: uso libre citando la autoría (Ministerio para la Transición Ecológica)"


def carpeta_snczi() -> Path:
    return config.RAW_DIR / "snczi"


def capas_del_zip(ruta: Path) -> list[str]:
    """Rutas ``zip://`` de cada shapefile del ZIP (MITECO lo reparte por demarcación)."""
    with zipfile.ZipFile(ruta) as archivo:
        shapefiles = [n for n in archivo.namelist() if n.lower().endswith(".shp")]
    return [f"zip://{ruta.as_posix()}!{nombre}" for nombre in shapefiles]


def leer_laminas(ruta: Path):
    """Todas las láminas de un ZIP en una GeoSeries (CRS métrico de áreas)."""
    import geopandas as gpd

    from cpd.etl.infraestructura import CRS_AREA

    partes = [gpd.read_file(capa, engine="pyogrio").geometry for capa in capas_del_zip(ruta)]
    if not partes:
        raise ValueError(f"{ruta.name} no contiene ningún shapefile")
    return pd.concat([p.to_crs(CRS_AREA) for p in partes], ignore_index=True)


def porcentaje_inundable(contornos, laminas) -> pd.Series:
    """``codigo_ine → %`` de la superficie del municipio dentro de las láminas."""
    from cpd.etl.infraestructura import CRS_AREA, porcentaje_suelo_industrial

    # Es el mismo cálculo que el del suelo industrial: % de un polígono cubierto por otros.
    porcentaje = porcentaje_suelo_industrial(contornos.geometry.to_crs(CRS_AREA), laminas)
    return pd.Series(porcentaje, index=contornos["codigo_ine"].to_numpy(), name=COLUMNA)


def _cubre(codigo_ine: pd.Series, provincias: tuple[str, ...] | None) -> pd.Series:
    """¿Qué municipios cubre un ZIP? (``None`` = todos menos Canarias)."""
    provincia = codigo_ine.str[:2]
    if provincias is None:
        return ~provincia.isin(PROVINCIAS_CANARIAS)
    return provincia.isin(provincias)


@dataclass
class ResumenInundacion:
    disponible: bool
    ficheros: int
    municipios_con_dato: int
    municipios_con_zona_inundable: int


def ejecutar() -> ResumenInundacion:
    """Calcula el % inundable con los ZIP que haya; sin ninguno, avisa y no escribe nada."""
    carpeta = carpeta_snczi()
    presentes = {n: c for n, c in FICHEROS_LAMINAS.items() if (carpeta / n).exists()}
    if not presentes:
        log.warning(
            "Sin láminas del SNCZI en %s: descárgalas de %s (piden CAPTCHA). "
            "El riesgo de inundación queda pendiente.",
            carpeta,
            URL_DESCARGA,
        )
        return ResumenInundacion(False, 0, 0, 0)
    from cpd.etl.geometrias import leer_contornos_municipios

    contornos = leer_contornos_municipios()
    resultado = pd.Series(float("nan"), index=contornos["codigo_ine"].to_numpy(), name=COLUMNA)
    for nombre, provincias in presentes.items():
        cubiertos = contornos[_cubre(contornos["codigo_ine"], provincias).to_numpy()]
        log.info("SNCZI %s: %d municipios", nombre, len(cubiertos))
        resultado.update(porcentaje_inundable(cubiertos, leer_laminas(carpeta / nombre)))
    tabla = resultado.rename_axis("codigo_ine").reset_index()
    tabla.to_parquet(config.PROCESSED_DIR / "inundacion_municipios.parquet", index=False)
    from cpd.etl.descargas import guardar_meta

    guardar_meta(
        carpeta,
        fuente="MITECO, SNCZI",
        url=URL_DESCARGA,
        licencia=LICENCIA,
        descripcion="Láminas de inundación de T = 100 años (descarga manual: pide CAPTCHA)",
    )
    return ResumenInundacion(
        disponible=True,
        ficheros=len(presentes),
        municipios_con_dato=int(tabla[COLUMNA].notna().sum()),
        municipios_con_zona_inundable=int((tabla[COLUMNA] > 0).sum()),
    )
