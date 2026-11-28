"""Informe de calidad de la capa silver (``reports/calidad.md``).

Por columna: % nulos, % imputados (si tiene marca), mínimo, mediana, máximo y nº de outliers
fuera de [Q1 - k·IQR, Q3 + k·IQR] (solo informativo). Incluye también el resumen de claves.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

PORCENTAJE = 100.0
SIN_VALOR = "—"


@dataclass(frozen=True)
class Diagnostico:
    """Hechos de la construcción que el informe debe reflejar."""

    clima_pendiente: bool
    altitud_aplicada: bool
    codigos_descartados: tuple[str, ...]
    correcciones_ixp: pd.DataFrame
    ixp_revisar: pd.DataFrame
    dist_ixp_recalculadas: int
    coincidencia_ccaa_pct: float
    imputados: dict[str, str] = field(default_factory=dict)


def _es_numerica(serie: pd.Series) -> bool:
    """Columna numérica y no booleana (las booleanas no tienen mínimo ni mediana útiles)."""
    return pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie)


def _outliers_iqr(serie: pd.Series, factor_iqr: float) -> int:
    """Nº de valores fuera de [Q1 - k·IQR, Q3 + k·IQR]."""
    valores = serie.dropna()
    if valores.empty:
        return 0
    q1, q3 = valores.quantile([0.25, 0.75])
    rango = factor_iqr * (q3 - q1)
    return int(((valores < q1 - rango) | (valores > q3 + rango)).sum())


def estadisticos_columna(
    tabla: pd.DataFrame, columna: str, marca: str | None, factor_iqr: float
) -> dict[str, Any]:
    """Fila del informe para una columna de la tabla."""
    serie = tabla[columna]
    fila: dict[str, Any] = {
        "columna": columna,
        "tipo": str(serie.dtype),
        "nulos_pct": PORCENTAJE * serie.isna().mean(),
        "imputados_pct": None,
        "minimo": None,
        "mediana": None,
        "maximo": None,
        "outliers": None,
    }
    if marca is not None:
        fila["imputados_pct"] = PORCENTAJE * tabla[marca].astype(bool).mean()
    if _es_numerica(serie):
        fila["minimo"] = serie.min()
        fila["mediana"] = serie.median()
        fila["maximo"] = serie.max()
        fila["outliers"] = _outliers_iqr(serie, factor_iqr)
    return fila


def tabla_calidad(
    tabla: pd.DataFrame, imputados: dict[str, str], factor_iqr: float
) -> pd.DataFrame:
    """Una fila de estadísticos por cada columna de ``tabla``.

    ``imputados`` mapea columna de valor -> columna booleana que marca la imputación.
    """
    filas = [
        estadisticos_columna(tabla, columna, imputados.get(columna), factor_iqr)
        for columna in tabla.columns
    ]
    return pd.DataFrame(filas)


def _formato(valor: Any) -> str:
    """Texto de una celda: números con 3 decimales y guion si no hay valor."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return SIN_VALOR
    if isinstance(valor, float):
        return f"{valor:.3f}"
    return str(valor)


def _tabla_markdown(tabla: pd.DataFrame) -> str:
    """Tabla en formato Markdown (sin dependencias externas)."""
    cabecera = "| " + " | ".join(str(c) for c in tabla.columns) + " |"
    separador = "|" + "|".join("---" for _ in tabla.columns) + "|"
    cuerpo = [
        "| " + " | ".join(_formato(v) for v in fila) + " |"
        for fila in tabla.itertuples(index=False)
    ]
    return "\n".join([cabecera, separador, *cuerpo])


def _seccion_resumen(resumen: dict[str, str]) -> str:
    """Lista de pares clave-valor del resumen."""
    return "\n".join(f"- **{clave}:** {valor}" for clave, valor in resumen.items())


def _tabla_ixp(tabla: pd.DataFrame, texto_vacio: str) -> str:
    """Tabla de IXP o el texto de «ninguno» si está vacía."""
    return _tabla_markdown(tabla) if not tabla.empty else texto_vacio


def redactar_informe(
    tabla: pd.DataFrame,
    diagnostico: Diagnostico,
    resumen: dict[str, str],
    notas: list[str],
    factor_iqr: float,
) -> str:
    """Texto Markdown completo de ``reports/calidad.md``."""
    calidad = tabla_calidad(tabla, diagnostico.imputados, factor_iqr)
    secciones = [
        "# Calidad de datos: capa silver `indicadores.parquet`",
        "Generado por `uv run python -m p3_planificacion_cpd.limpieza`. No editar a mano.",
        "## Resumen",
        _seccion_resumen(resumen),
        "## Columnas",
        f"Outliers: fuera de 1,5·IQR (k = {factor_iqr}), solo informativo.",
        _tabla_markdown(calidad),
        "## Correcciones de coordenadas de IXP",
        _tabla_ixp(diagnostico.correcciones_ixp, "Ninguna."),
        "## IXP a revisar (nombre con ciudad y coordenadas lejanas, sin corregir)",
        _tabla_ixp(diagnostico.ixp_revisar, "Ninguno."),
        "## Notas",
        "\n".join(f"- {nota}" for nota in notas),
    ]
    return "\n\n".join(secciones) + "\n"


def escribir_informe(texto: str, ruta: Any) -> None:
    """Escribe el informe en ``ruta`` (crea la carpeta si no existe)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
