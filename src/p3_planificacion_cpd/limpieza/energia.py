"""Energía: porcentaje de generación renovable por CCAA (REE, último año disponible)."""

from __future__ import annotations

import pandas as pd

from p3_planificacion_cpd.limpieza.comun import ultimo_anio_por, validar_columnas

COLUMNAS_REE = ["cod_ccaa", "anio", "pct_renovable"]


def pct_renovable_por_ccaa(renovable: pd.DataFrame) -> pd.DataFrame:
    """``pct_renovable`` del último año de cada CCAA, con la clave ``cod_ccaa_ine``."""
    validar_columnas(renovable, COLUMNAS_REE, "ree_renovable")
    ultimo = ultimo_anio_por(renovable, "cod_ccaa")
    return pd.DataFrame(
        {"cod_ccaa_ine": ultimo["cod_ccaa"].astype("str"), "pct_renovable": ultimo["pct_renovable"]}
    ).reset_index(drop=True)
