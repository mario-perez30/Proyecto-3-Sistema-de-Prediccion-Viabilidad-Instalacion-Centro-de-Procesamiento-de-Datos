"""Selección de las variables explicativas, sin fuga de información."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from cpd.validacion.parametros import (
    CLAVE,
    ETIQUETA,
    EXCLUIR_OTRAS,
    EXCLUIR_POR_FUGA,
    GRUPO,
    MOTIVO_FUGA,
    PREFIJOS_FUGA,
    PREFIJOS_SALIDA_PUNTUACION,
    SUFIJOS_MARCA_IMPUTACION,
)

MOTIVO_MARCA = "Marca de imputación: describe el tratamiento del dato, no el territorio."
MOTIVO_BOOLEANA = "Booleana (marca o indicador derivado): no es un indicador numérico bruto."
MOTIVO_NO_NUMERICA = "No numérica."
MOTIVO_CONSTANTE = "Constante: no aporta información."
MOTIVO_ESPECIAL = "Clave, etiqueta o grupo de validación."
MOTIVO_SENSIBILIDAD = "Excluida en el análisis de sensibilidad."
MOTIVO_SALIDA = "Resultado de la puntuación de viabilidad, no una variable de entrada."
MOTIVO_POR_GRUPO = "Constante dentro de cada comunidad: identifica la comunidad, no el municipio."


@dataclass(frozen=True)
class SeleccionVariables:
    """Variables que entran al modelo y las descartadas con su motivo."""

    columnas: tuple[str, ...]
    descartadas: dict[str, str]


def validar_tabla(tabla: pd.DataFrame) -> pd.DataFrame:
    """Comprueba clave única y etiqueta y grupo sin nulos; devuelve la tabla con índice limpio."""
    faltan = [c for c in (CLAVE, ETIQUETA, GRUPO) if c not in tabla.columns]
    if faltan:
        raise ValueError(f"Faltan columnas obligatorias: {', '.join(faltan)}")
    if tabla[[ETIQUETA, GRUPO]].isna().any().any():
        raise ValueError("La etiqueta y el grupo no pueden tener nulos")
    if tabla[CLAVE].duplicated().any():
        raise ValueError(f"La clave '{CLAVE}' debe ser única")
    return tabla.reset_index(drop=True)


def _constante_por_grupo(tabla: pd.DataFrame, columna: str) -> bool:
    """¿Toma la variable un único valor dentro de cada grupo (variable de comunidad)?"""
    return bool((tabla.groupby(GRUPO)[columna].nunique(dropna=False) <= 1).all())


def _motivo_descarte(tabla: pd.DataFrame, columna: str, extra: frozenset[str]) -> str | None:
    """Por qué se descarta la columna, o ``None`` si entra al modelo."""
    if columna in EXCLUIR_POR_FUGA or columna.startswith(PREFIJOS_FUGA):
        return MOTIVO_FUGA
    if columna in (CLAVE, ETIQUETA, GRUPO):
        return MOTIVO_ESPECIAL
    if columna in EXCLUIR_OTRAS:
        return EXCLUIR_OTRAS[columna]
    if columna.startswith(PREFIJOS_SALIDA_PUNTUACION):
        return MOTIVO_SALIDA
    if columna in extra:
        return MOTIVO_SENSIBILIDAD
    if columna.endswith(SUFIJOS_MARCA_IMPUTACION):
        return MOTIVO_MARCA
    if pd.api.types.is_bool_dtype(tabla[columna]):
        return MOTIVO_BOOLEANA
    if not pd.api.types.is_numeric_dtype(tabla[columna]):
        return MOTIVO_NO_NUMERICA
    if tabla[columna].nunique(dropna=True) <= 1:
        return MOTIVO_CONSTANTE
    if _constante_por_grupo(tabla, columna):
        return MOTIVO_POR_GRUPO
    return None


def seleccionar_columnas(
    tabla: pd.DataFrame, excluir_extra: tuple[str, ...] = ()
) -> SeleccionVariables:
    """Elige las variables del modelo: numéricas brutas sin fuga, marcas ni constantes.

    Quedan fuera: lo derivado de los CPD existentes (``n_cpd_existentes``, ``dist_cpd_km``…),
    la puntuación de viabilidad y sus notas (el contraste con ella debe ser independiente),
    las coordenadas, las marcas de imputación, las booleanas, las constantes y las variables
    que valen lo mismo en toda una comunidad (en la validación espacial solo servirían para
    reconocer la comunidad). ``excluir_extra`` añade exclusiones (sensibilidad).
    """
    extra = frozenset(excluir_extra)
    elegidas: list[str] = []
    descartadas: dict[str, str] = {}
    for columna in tabla.columns:
        motivo = _motivo_descarte(tabla, columna, extra)
        if motivo is None:
            elegidas.append(columna)
        else:
            descartadas[columna] = motivo
    if not elegidas:
        raise ValueError("No queda ninguna variable tras las exclusiones")
    return SeleccionVariables(tuple(elegidas), descartadas)


def extraer_xyg(
    tabla: pd.DataFrame, columnas: tuple[str, ...]
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Matriz de variables (float), etiqueta (0/1) y grupos (texto)."""
    x = tabla[list(columnas)].astype("float64")
    y = tabla[ETIQUETA].astype(int).to_numpy()
    grupos = tabla[GRUPO].astype(str).to_numpy()
    return x, y, grupos
