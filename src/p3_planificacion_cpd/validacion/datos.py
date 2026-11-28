"""Carga de indicadores y selección de variables de M4 (sin fuga de información)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from p3_planificacion_cpd import rutas

MOTIVO_MARCA = "Marca de imputación: describe el tratamiento del dato, no el territorio."
MOTIVO_BOOLEANA = "Booleana (marca o indicador derivado): no es un indicador numérico bruto."
MOTIVO_NO_NUMERICA = "No numérica."
MOTIVO_CONSTANTE = "Constante: no aporta información."
MOTIVO_COLUMNA_ESPECIAL = "Clave, etiqueta o grupo de validación."
MOTIVO_SENSIBILIDAD = "Excluida en el análisis de sensibilidad."


@dataclass(frozen=True)
class SeleccionVariables:
    """Variables que entran al modelo y las descartadas con su motivo."""

    columnas: tuple[str, ...]
    descartadas: dict[str, str]


def cargar_indicadores(cfg: dict[str, Any], ruta: Path | None = None) -> pd.DataFrame:
    """Lee la tabla de indicadores de silver y comprueba que tiene etiqueta, grupo y clave.

    Lanza FileNotFoundError si no existe el parquet y ValueError si faltan columnas
    o si la etiqueta o el grupo tienen nulos.
    """
    destino = ruta or rutas.SILVER / cfg["entradas"]["indicadores"]
    if not destino.is_file():
        raise FileNotFoundError(f"No existe {destino}: ejecuta antes la capa silver")
    return validar_tabla(pd.read_parquet(destino), cfg)


def validar_tabla(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Valida columnas obligatorias, ausencia de nulos en etiqueta/grupo y clave única."""
    datos = cfg["datos"]
    obligatorias = [datos["clave"], datos["etiqueta"], datos["grupo"]]
    faltan = [c for c in obligatorias if c not in df.columns]
    if faltan:
        raise ValueError(f"Faltan columnas obligatorias en indicadores: {', '.join(faltan)}")
    if df[[datos["etiqueta"], datos["grupo"]]].isna().any().any():
        raise ValueError("La etiqueta y el grupo no pueden tener nulos")
    if df[datos["clave"]].duplicated().any():
        raise ValueError(f"La clave '{datos['clave']}' debe ser única")
    return df.reset_index(drop=True)


def _motivo_descarte(
    df: pd.DataFrame, col: str, cfg: dict[str, Any], extra: frozenset[str]
) -> str | None:
    """Devuelve por qué se descarta la columna o None si entra al modelo."""
    columnas, datos = cfg["columnas"], cfg["datos"]
    if col in columnas["excluir_por_fuga"]:
        return columnas["motivo_fuga"]
    if col in (datos["clave"], datos["etiqueta"], datos["grupo"]):
        return MOTIVO_COLUMNA_ESPECIAL
    if col in columnas["excluir_otras"]:
        return columnas["excluir_otras"][col]
    if col in extra:
        return MOTIVO_SENSIBILIDAD
    if col.endswith(tuple(columnas["sufijos_marca_imputacion"])):
        return MOTIVO_MARCA
    if pd.api.types.is_bool_dtype(df[col]):
        return MOTIVO_BOOLEANA
    if not pd.api.types.is_numeric_dtype(df[col]):
        return MOTIVO_NO_NUMERICA
    if df[col].nunique(dropna=True) <= 1:
        return MOTIVO_CONSTANTE
    return None


def seleccionar_columnas(
    df: pd.DataFrame, cfg: dict[str, Any], excluir_extra: tuple[str, ...] = ()
) -> SeleccionVariables:
    """Elige las variables del modelo: numéricas brutas sin fuga, marcas ni constantes.

    `excluir_extra` añade exclusiones (variantes de sensibilidad). Comprueba al final que
    ninguna columna de `excluir_por_fuga` ha entrado.
    """
    extra = frozenset(excluir_extra)
    elegidas: list[str] = []
    descartadas: dict[str, str] = {}
    for col in df.columns:
        motivo = _motivo_descarte(df, col, cfg, extra)
        if motivo is None:
            elegidas.append(col)
        else:
            descartadas[col] = motivo
    fugas = set(elegidas) & set(cfg["columnas"]["excluir_por_fuga"])
    if fugas:
        raise ValueError(f"Columnas con fuga de información entre las variables: {sorted(fugas)}")
    if not elegidas:
        raise ValueError("No queda ninguna variable tras las exclusiones")
    return SeleccionVariables(tuple(elegidas), descartadas)


def extraer_xyg(
    df: pd.DataFrame, cfg: dict[str, Any], columnas: tuple[str, ...]
) -> tuple[pd.DataFrame, Any, Any]:
    """Devuelve la matriz de variables (float), la etiqueta (0/1) y los grupos (texto)."""
    datos = cfg["datos"]
    x = df[list(columnas)].astype("float64")
    y = df[datos["etiqueta"]].astype(int).to_numpy()
    grupos = df[datos["grupo"]].astype(str).to_numpy()
    return x, y, grupos
