"""Une las fuentes en la tabla municipio × indicador y escribe la capa silver.

Entrada: ``data/silver/geo/`` y ``data/bronze/``. Salida: ``data/silver/indicadores.parquet``
(una fila por ``cod_ine``) y ``reports/calidad.md``.

Punto de entrada: ``uv run python -m p3_planificacion_cpd.limpieza``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.limpieza import (
    calidad,
    clima,
    conectividad,
    energia,
    ixp,
    precios,
    talento,
)
from p3_planificacion_cpd.limpieza.ccaa import (
    COLUMNA_CCAA_INE,
    asignar_cod_ccaa_ine,
    validar_mapa_provincias,
)

LOG = logging.getLogger(__name__)

COLUMNAS_BASE = ["cod_ine", "nombre", "cod_provincia", "provincia", "superficie_km2", "lon", "lat"]
COLUMNA_CCAA_FUENTE = "cod_ccaa"  # código de CCAA de Opendatasoft (solo para comprobar)
COLUMNA_CLAVE = "cod_ine"
COLUMNA_DISTANCIA_IXP = ixp.COLUMNA_DISTANCIA_IXP
FUENTE_CLIMA = "aemet_clima"
IMPUTADOS = {
    "salario_medio_eur": "salario_medio_imputado",
    "precio_suelo_urbano_eur_m2": "precio_suelo_imputado",
    "estres_hidrico_score": "estres_hidrico_imputado",
}
LLAVES_FUENTES = [
    "ree_renovable",
    "salario",
    "educacion",
    "poblacion",
    "agua",
    "suelo_precio",
    "cobertura",
    "ixp",
    "aemet_inventario",
]


@dataclass(frozen=True)
class Entradas:
    """Tablas de entrada ya leídas. ``clima`` es None mientras falte la fuente AEMET."""

    municipios: pd.DataFrame
    indicadores_geo: pd.DataFrame
    fuentes: dict[str, pd.DataFrame]
    clima: pd.DataFrame | None


def cargar_entradas(cfg: dict[str, Any]) -> Entradas:
    """Lee las tablas de silver/geo y de bronze indicadas en la configuración."""
    geo = rutas.SILVER / "geo"
    municipios = pd.read_parquet(geo / "municipios.parquet", columns=[*COLUMNAS_BASE, "cod_ccaa"])
    indicadores_geo = pd.read_parquet(geo / "indicadores_geo.parquet")
    fuentes = {
        clave: pd.read_parquet(rutas.BRONZE / cfg["fuentes"][clave]) for clave in LLAVES_FUENTES
    }
    ruta_clima = rutas.BRONZE / cfg["fuentes"][FUENTE_CLIMA]
    clima_tabla = pd.read_parquet(ruta_clima) if ruta_clima.is_file() else None
    return Entradas(municipios, indicadores_geo, fuentes, clima_tabla)


def _base(municipios: pd.DataFrame, provincia_a_ccaa: dict[str, str]) -> pd.DataFrame:
    """Municipios con las columnas base y el código INE de CCAA derivado de la provincia."""
    base = municipios[COLUMNAS_BASE].copy()
    base[COLUMNA_CCAA_INE] = asignar_cod_ccaa_ine(base["cod_provincia"], provincia_a_ccaa)
    return base


def _unir_por(base: pd.DataFrame, tabla: pd.DataFrame, clave: str) -> pd.DataFrame:
    """Left join que exige una fila por clave en la tabla de la derecha."""
    return base.merge(tabla, on=clave, how="left", validate="many_to_one")


def _clima_municipio(base: pd.DataFrame, entradas: Entradas, cfg: dict[str, Any]) -> pd.DataFrame:
    """Clima por municipio, o columnas a NaN si la fuente AEMET aún no existe."""
    if entradas.clima is None:
        LOG.warning("Falta la fuente AEMET (%s): columnas de clima a NaN", FUENTE_CLIMA)
        return clima.clima_pendiente_nan(base[COLUMNA_CLAVE])
    estaciones = clima.estaciones_con_dato(
        entradas.clima, entradas.fuentes["aemet_inventario"], cfg["clima"]
    )
    return clima.clima_por_municipio(base, estaciones, cfg["clima"], _radio_km(cfg))


def _radio_km(cfg: dict[str, Any]) -> float:
    """Radio medio de la Tierra compartido con la capa geo (config/geo.yaml)."""
    return float(cargar_yaml("geo")["indicadores"]["radio_tierra_km"])


def _ixp(
    entradas: Entradas, cfg: dict[str, Any]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Corrige las coordenadas de IXP y devuelve (distancia recalculada, registro, revisar)."""
    cfg_ixp = cfg["ixp"]
    corregida, registro = ixp.aplicar_correcciones_ixp(
        entradas.fuentes["ixp"], cfg_ixp["correcciones"]
    )
    ciudades = pd.DataFrame(
        [
            {"ciudad": c["ciudad"], "lat": c["lat"], "lon": c["lon"]}
            for c in cfg_ixp["correcciones"].values()
        ]
    ).drop_duplicates()
    revisar = ixp.ixp_a_revisar(corregida, ciudades, cfg_ixp["umbral_revision_km"], _radio_km(cfg))
    return corregida, registro, revisar


def construir_tabla(
    entradas: Entradas, cfg: dict[str, Any]
) -> tuple[pd.DataFrame, calidad.Diagnostico]:
    """Tabla silver (una fila por municipio) y el diagnóstico para el informe."""
    mapa = cfg["ccaa_ine"]["provincia_a_ccaa"]
    validar_mapa_provincias(mapa)
    radio = _radio_km(cfg)
    municipios = entradas.municipios
    base = _base(municipios, mapa)
    f = entradas.fuentes

    tabla = _unir_por(base, energia.pct_renovable_por_ccaa(f["ree_renovable"]), COLUMNA_CCAA_INE)
    poblacion = talento.poblacion_por_ccaa(f["poblacion"], mapa)
    salario = talento.salario_por_ccaa(f["salario"], poblacion)
    tabla = _unir_por(tabla, salario, COLUMNA_CCAA_INE)
    estudios = talento.estudios_superiores_por_ccaa(
        f["educacion"], cfg["talento"]["nivel_educacion"]
    )
    tabla = _unir_por(tabla, estudios, COLUMNA_CCAA_INE)

    suelo = precios.precio_suelo_por_provincia(
        f["suelo_precio"], municipios, cfg["precios"]["suelo"], radio
    )
    tabla = _unir_por(tabla, suelo, "cod_provincia")
    tabla["precio_agua_eur_m3"] = precios.precio_agua_nacional(
        f["agua"], cfg["precios"]["agua_ambito"]
    )

    cobertura, descartados = conectividad.cobertura_por_municipio(
        f["cobertura"], municipios[COLUMNA_CLAVE], cfg["conectividad"]
    )
    tabla = _unir_por(tabla, cobertura, COLUMNA_CLAVE)

    corregida, registro, revisar = _ixp(entradas, cfg)
    dist_ixp = ixp.distancia_a_ixp_km(base, corregida, radio)
    cambiadas = int(np.sum(~np.isclose(dist_ixp, entradas.indicadores_geo[COLUMNA_DISTANCIA_IXP])))
    indicadores = entradas.indicadores_geo.copy()
    indicadores[COLUMNA_DISTANCIA_IXP] = dist_ixp
    tabla = _unir_por(tabla, indicadores, COLUMNA_CLAVE)

    tabla = _unir_por(tabla, _clima_municipio(base, entradas, cfg), COLUMNA_CLAVE)
    coincidencia = float((base[COLUMNA_CCAA_INE] == municipios[COLUMNA_CCAA_FUENTE]).mean())

    diagnostico = calidad.Diagnostico(
        clima_pendiente=entradas.clima is None,
        altitud_aplicada=cfg["clima"]["columna_altitud_municipio"] in base.columns,
        codigos_descartados=tuple(descartados),
        correcciones_ixp=registro,
        ixp_revisar=revisar,
        dist_ixp_recalculadas=cambiadas,
        coincidencia_ccaa_pct=100.0 * coincidencia,
        imputados=IMPUTADOS,
    )
    return tabla, diagnostico


def validar_tabla(tabla: pd.DataFrame, municipios: pd.DataFrame) -> None:
    """Falla si hay ``cod_ine`` duplicados, huérfanos o municipios sin fila."""
    duplicados = int(tabla[COLUMNA_CLAVE].duplicated().sum())
    if duplicados:
        raise ValueError(f"La tabla silver tiene {duplicados} cod_ine duplicados")
    codigos_tabla = set(tabla[COLUMNA_CLAVE])
    codigos_mapa = set(municipios[COLUMNA_CLAVE])
    huerfanos = sorted(codigos_tabla - codigos_mapa)
    if huerfanos:
        raise ValueError(f"cod_ine huérfanos respecto a municipios: {huerfanos[:10]}")
    faltan = len(codigos_mapa - codigos_tabla)
    if faltan or len(tabla) != len(municipios):
        raise ValueError(f"Faltan municipios en la tabla silver: {faltan}")


def _resumen(tabla: pd.DataFrame, diagnostico: calidad.Diagnostico) -> dict[str, str]:
    """Claves del informe: filas, duplicados, coincidencias y estado de las fuentes."""
    return {
        "Filas": str(len(tabla)),
        "cod_ine duplicados": str(int(tabla[COLUMNA_CLAVE].duplicated().sum())),
        "cod_ine huérfanos respecto a municipios": "0",
        "clima_pendiente": str(diagnostico.clima_pendiente),
        "Corrección por altitud aplicada": str(diagnostico.altitud_aplicada),
        "Coincidencia CCAA derivada vs. fuente": f"{diagnostico.coincidencia_ccaa_pct:.1f} %",
        "Códigos de cobertura descartados": ", ".join(diagnostico.codigos_descartados) or "ninguno",
        "dist_ixp_km recalculadas con coordenadas corregidas": str(
            diagnostico.dist_ixp_recalculadas
        ),
    }


def _notas() -> list[str]:
    """Aproximaciones y decisiones que el informe debe declarar."""
    return [
        "`precio_agua_eur_m3` es un único valor nacional del INE, aplicado a todos los municipios.",
        "`precio_suelo_urbano_eur_m2` de Ceuta y Melilla se imputa con la provincia más cercana.",
        "`salario_medio_eur` de Ceuta y Melilla: media nacional ponderada por población.",
        "Clima: columnas a NaN mientras falte `data/bronze/aemet/clima_estaciones.parquet`.",
        "Decisiones registradas en `documentacion/bitacora.md`.",
    ]


def main() -> None:
    """Construye la capa silver, la guarda en Parquet y escribe ``reports/calidad.md``."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = cargar_yaml("limpieza")
    entradas = cargar_entradas(cfg)
    tabla, diagnostico = construir_tabla(entradas, cfg)
    validar_tabla(tabla, entradas.municipios)
    destino = rutas.SILVER / cfg["salida"]["silver"]
    destino.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_parquet(destino, index=False)
    LOG.info("Escrita %s: %d filas, %d columnas", destino, len(tabla), tabla.shape[1])
    informe = calidad.redactar_informe(
        tabla, diagnostico, _resumen(tabla, diagnostico), _notas(), cfg["calidad"]["factor_iqr"]
    )
    calidad.escribir_informe(informe, rutas.RAIZ / cfg["salida"]["calidad"])
    LOG.info("Informe de calidad: %s", rutas.RAIZ / cfg["salida"]["calidad"])
