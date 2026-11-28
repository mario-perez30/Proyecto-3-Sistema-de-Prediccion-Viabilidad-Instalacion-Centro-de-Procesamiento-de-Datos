"""Talento por CCAA (INE): salario medio e % de población con estudios superiores.

El salario no trae Ceuta ni Melilla. Se imputan con la media nacional ponderada por la población
de las CCAA con dato (la población del último año de ``poblacion.parquet``). Se marca con
``salario_medio_imputado``.
"""

from __future__ import annotations

import pandas as pd

from p3_planificacion_cpd.limpieza.ccaa import CODIGOS_CCAA, COLUMNA_CCAA_INE, asignar_cod_ccaa_ine
from p3_planificacion_cpd.limpieza.comun import media_ponderada, ultimo_anio_por, validar_columnas

COLUMNAS_SALARIO = ["cod_ccaa", "salario_medio_anual_eur", "anio"]
COLUMNAS_EDUCACION = ["cod_ccaa", "nivel", "pct_poblacion_16_mas", "anio"]
COLUMNAS_POBLACION = ["cod_ine", "poblacion", "anio"]
COLUMNA_SALARIO = "salario_medio_eur"
COLUMNA_SALARIO_IMPUTADO = "salario_medio_imputado"
COLUMNA_ESTUDIOS = "pct_estudios_superiores"


def poblacion_por_ccaa(poblacion: pd.DataFrame, provincia_a_ccaa: dict[str, str]) -> pd.Series:
    """Población del último año por CCAA INE (índice ``cod_ccaa_ine``)."""
    validar_columnas(poblacion, COLUMNAS_POBLACION, "poblacion")
    ultimo = poblacion[poblacion["anio"] == poblacion["anio"].max()].copy()
    ultimo[COLUMNA_CCAA_INE] = asignar_cod_ccaa_ine(ultimo["cod_ine"].str[:2], provincia_a_ccaa)
    return ultimo.groupby(COLUMNA_CCAA_INE)["poblacion"].sum()


def salario_por_ccaa(salario: pd.DataFrame, poblacion_ccaa: pd.Series) -> pd.DataFrame:
    """Salario medio anual (€) de las 19 CCAA; las que no tienen dato se imputan.

    La imputación es la media nacional ponderada por la población de las CCAA con dato.
    Devuelve ``cod_ccaa_ine``, ``salario_medio_eur`` y ``salario_medio_imputado``.
    """
    validar_columnas(salario, COLUMNAS_SALARIO, "salario")
    ultimo = ultimo_anio_por(salario, "cod_ccaa")
    con_dato = pd.Series(
        ultimo["salario_medio_anual_eur"].to_numpy(),
        index=ultimo["cod_ccaa"].astype("str").to_numpy(),
    )
    media_nacional = media_ponderada(con_dato, poblacion_ccaa.reindex(con_dato.index))
    cod_ccaa = list(CODIGOS_CCAA)
    salida = pd.DataFrame({COLUMNA_CCAA_INE: cod_ccaa})
    salida[COLUMNA_SALARIO] = salida[COLUMNA_CCAA_INE].map(con_dato)
    salida[COLUMNA_SALARIO_IMPUTADO] = salida[COLUMNA_SALARIO].isna()
    salida[COLUMNA_SALARIO] = salida[COLUMNA_SALARIO].fillna(media_nacional)
    return salida


def estudios_superiores_por_ccaa(educacion: pd.DataFrame, nivel: str) -> pd.DataFrame:
    """% de población de 16 o más años con estudios superiores, último año por CCAA."""
    validar_columnas(educacion, COLUMNAS_EDUCACION, "educacion")
    filtrada = educacion[educacion["nivel"] == nivel]
    ultimo = ultimo_anio_por(filtrada, "cod_ccaa")
    return pd.DataFrame(
        {
            COLUMNA_CCAA_INE: ultimo["cod_ccaa"].astype("str"),
            COLUMNA_ESTUDIOS: ultimo["pct_poblacion_16_mas"],
        }
    ).reset_index(drop=True)
