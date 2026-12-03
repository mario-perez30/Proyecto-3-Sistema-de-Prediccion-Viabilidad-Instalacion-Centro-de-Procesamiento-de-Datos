"""Validación honesta de la puntuación de viabilidad con los CPD reales, por municipio.

La validación de ``viabilidad.validar_con_cpd_existentes`` mira en qué percentil caen los
municipios con CPD de PeeringDB. Tiene tres debilidades, medidas en el análisis de fiabilidad
del 03-12-2026 (``docs/04``, sección 4.15):

1. Los pesos se revisaron con esos mismos CPD: no es una validación independiente.
2. No se compara con nada: una nota que solo midiera «ciudad grande» también saldría bien.
3. Da una cifra sin incertidumbre, con pocos municipios positivos.

Aquí, entre los municipios **candidatos** y contando **cada municipio una vez**, se calcula el
ROC-AUC de la nota (probabilidad de que un municipio con CPD puntúe más que uno sin él; 0,5 =
azar) con su intervalo bootstrap del 95 %, y el de una **referencia ingenua**: la población del
municipio. Se repite en tres conjuntos:

* ``todos``: PeeringDB y OpenStreetMap (``cpd.etl.centros_datos``).
* ``grandes_operadores``: solo operadores de colocation e hiperescala, los comparables a un CPD
  grande como el que evalúa la plataforma. Es la validación principal.
* ``osm_no_vistos``: municipios con CPD solo en OpenStreetMap; los de PeeringDB, con los que se
  revisaron los pesos, se quitan también de los negativos. Es la única muestra no usada para
  ajustar, así que **no debe usarse para reajustar los pesos**.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

log = logging.getLogger(__name__)

CLAVE = "codigo_ine"
#: Operadores internacionales de colocation e hiperescala presentes en España (nombre u operador
#: del CPD, sin distinguir mayúsculas). Excluye CPD corporativos, de la administración y de
#: proveedores locales, que se ubican donde está su organización y no por idoneidad del sitio.
OPERADORES_GRANDES: tuple[str, ...] = (
    "equinix", "digital realty", "interxion", "global switch", "data4", "data 4", "ntt",
    "edgeconnex", "cyrusone", "iron mountain", "merlin edged", "pure dc", "microsoft",
    "amazon", "start campus",
)  # fmt: skip
FUENTE_AJUSTE = "peeringdb"
FUENTE_CONTRASTE = "osm"
N_BOOTSTRAP = 1_000
SEMILLA = 42
#: Con menos municipios positivos, el AUC y su intervalo no significan nada.
MIN_POSITIVOS = 5


def es_operador_grande(existentes: pd.DataFrame) -> pd.Series:
    """¿Es cada CPD de un operador de ``OPERADORES_GRANDES``? (por nombre u operador)."""
    texto = (
        existentes["nombre"].fillna("").astype(str)
        + " "
        + existentes["operador"].fillna("").astype(str)
    ).str.lower()
    patron = "|".join(OPERADORES_GRANDES)
    return texto.str.contains(patron, regex=True)


def auc_con_intervalo(
    y: np.ndarray | pd.Series,
    puntuacion: np.ndarray | pd.Series,
    n_bootstrap: int = N_BOOTSTRAP,
    semilla: int = SEMILLA,
    min_positivos: int = MIN_POSITIVOS,
) -> dict[str, Any] | None:
    """ROC-AUC con intervalo bootstrap del 95 %, o ``None`` si hay pocos positivos.

    El bootstrap remuestrea positivos y negativos por separado (estratificado), para que cada
    réplica tenga los mismos positivos que la muestra original.
    """
    etiqueta = np.asarray(y, dtype=bool)
    valores = np.asarray(puntuacion, dtype=float)
    positivos, negativos = np.flatnonzero(etiqueta), np.flatnonzero(~etiqueta)
    if len(positivos) < min_positivos or len(negativos) == 0:
        return None
    rng = np.random.default_rng(semilla)
    unos, ceros = np.ones(len(positivos)), np.zeros(len(negativos))
    replicas = [
        roc_auc_score(
            np.r_[unos, ceros],
            np.r_[
                valores[rng.choice(positivos, len(positivos))],
                valores[rng.choice(negativos, len(negativos))],
            ],
        )
        for _ in range(n_bootstrap)
    ]
    bajo, alto = np.percentile(replicas, [2.5, 97.5])
    return {
        "auc": round(float(roc_auc_score(etiqueta, valores)), 3),
        "ic95": [round(float(bajo), 3), round(float(alto), 3)],
        "n_positivos": int(len(positivos)),
    }


def _conjunto(
    candidatos: pd.DataFrame, positivos: set, fuera: set, min_positivos: int
) -> dict[str, Any]:
    """Nota y referencia de población para un conjunto de municipios positivos."""
    tabla = candidatos[~candidatos[CLAVE].isin(fuera)]
    y = tabla[CLAVE].isin(positivos).to_numpy()
    nota = auc_con_intervalo(y, tabla["puntuacion"], min_positivos=min_positivos)
    referencia = auc_con_intervalo(
        y, np.log1p(tabla["poblacion"].clip(lower=0)), min_positivos=min_positivos
    )
    diferencia = (
        round(nota["auc"] - referencia["auc"], 3) if nota is not None and referencia else None
    )
    return {
        "n_candidatos": int(len(tabla)),
        "n_municipios_con_cpd": int(y.sum()),
        "nota": nota,
        "referencia_poblacion": referencia,
        "diferencia_auc": diferencia,
    }


def validar_por_municipio(
    puntuacion: pd.DataFrame, asignacion: pd.DataFrame, min_positivos: int = MIN_POSITIVOS
) -> dict[str, Any]:
    """AUC de la nota y de la población entre candidatos, en los tres conjuntos de CPD.

    Args:
        puntuacion: salida de ``viabilidad.puntuar`` (``codigo_ine``, ``excluido``,
            ``puntuacion``, ``poblacion``).
        asignacion: CPD asignados a municipio (``cpd.validacion.objetivo.asignar_cpd``), con
            ``fuente``, ``nombre``, ``operador`` y ``codigo_ine`` (NaN si no se asignó).
    """
    candidatos = puntuacion.loc[~puntuacion["excluido"].astype(bool)]
    asignados = asignacion.dropna(subset=[CLAVE])
    en_candidatos = asignados[CLAVE].isin(candidatos[CLAVE])
    validos = asignados[en_candidatos]
    de_ajuste = set(validos.loc[validos["fuente"] == FUENTE_AJUSTE, CLAVE])
    de_contraste = set(validos.loc[validos["fuente"] == FUENTE_CONTRASTE, CLAVE])
    grandes = set(validos.loc[es_operador_grande(validos), CLAVE])
    conjuntos = {
        "todos": _conjunto(candidatos, set(validos[CLAVE]), set(), min_positivos),
        "grandes_operadores": _conjunto(candidatos, grandes, set(), min_positivos),
        "osm_no_vistos": _conjunto(candidatos, de_contraste - de_ajuste, de_ajuste, min_positivos),
    }
    for nombre, conjunto in conjuntos.items():
        if conjunto["nota"] is None:
            log.warning("Validación «%s»: menos de %d municipios con CPD", nombre, min_positivos)
    return {
        "municipios_con_cpd_excluidos": int(asignados.loc[~en_candidatos, CLAVE].nunique()),
        "conjuntos": conjuntos,
    }


def ejecutar(puntuacion: pd.DataFrame) -> dict[str, Any]:
    """Asigna los CPD existentes a su municipio (contorno) y valida la puntuación con ellos."""
    from cpd.etl import centros_datos
    from cpd.validacion import objetivo

    existentes = centros_datos.cargar()
    if "fuente" not in existentes:  # sin la tabla combinada, solo hay PeeringDB
        existentes = existentes.assign(fuente=FUENTE_AJUSTE)
    if "operador" not in existentes:
        existentes = existentes.assign(operador=None)
    asignacion = objetivo.asignar_cpd(
        existentes, puntuacion[[CLAVE, "lat", "lon"]], objetivo.cargar_contornos()
    )
    return validar_por_municipio(puntuacion, asignacion)
