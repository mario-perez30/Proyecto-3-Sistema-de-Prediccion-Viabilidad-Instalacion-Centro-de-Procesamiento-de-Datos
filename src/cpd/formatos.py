"""Formato de números en español: miles con punto y decimales con coma (sin streamlit)."""

from __future__ import annotations

import math

from cpd import idioma

SIN_DATO = "—"
EUR_POR_MEUR = 1e6
MARCA_TEMPORAL = "\x00"  # separa los pasos del intercambio de «,» y «.»


def _es_finito(valor: float | None) -> bool:
    return valor is not None and math.isfinite(valor)


def fmt_num(valor: float | None, decimales: int = 0) -> str:
    """``1234567.891`` con 2 decimales -> ``1.234.567,89`` (``1,234,567.89`` en inglés).

    ``None`` o NaN -> «—». El separador sigue el idioma de :mod:`cpd.idioma`.
    """
    if not _es_finito(valor):
        return SIN_DATO
    texto = f"{valor:,.{decimales}f}"
    if idioma.actual() == "en":
        return texto
    return texto.replace(",", MARCA_TEMPORAL).replace(".", ",").replace(MARCA_TEMPORAL, ".")


def fmt_meur(euros: float | None, decimales: int = 1) -> str:
    """Euros a millones: ``12345678`` -> ``12,3 M€``."""
    if not _es_finito(euros):
        return SIN_DATO
    return f"{fmt_num(euros / EUR_POR_MEUR, decimales)} M€"


def fmt_eur(euros: float | None, decimales: int = 0) -> str:
    """Euros con separadores españoles: ``1234.5`` -> ``1.235 €``."""
    if not _es_finito(euros):
        return SIN_DATO
    return f"{fmt_num(euros, decimales)} €"


def fmt_pct(fraccion: float | None, decimales: int = 1) -> str:
    """Fracción a porcentaje: ``0.1234`` -> ``12,3 %``."""
    if not _es_finito(fraccion):
        return SIN_DATO
    return f"{fmt_num(fraccion * 100, decimales)} %"
