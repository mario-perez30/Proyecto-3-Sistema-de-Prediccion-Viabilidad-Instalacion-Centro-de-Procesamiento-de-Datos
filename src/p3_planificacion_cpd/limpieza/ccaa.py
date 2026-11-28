"""Código INE de comunidad o ciudad autónoma (CCAA) de cada municipio, derivado de su provincia."""

from __future__ import annotations

import pandas as pd

COLUMNA_CCAA_INE = "cod_ccaa_ine"
NUMERO_PROVINCIAS = 52
CODIGOS_CCAA = tuple(f"{codigo:02d}" for codigo in range(1, 20))


def validar_mapa_provincias(provincia_a_ccaa: dict[str, str]) -> None:
    """Comprueba que hay 52 provincias, que cada una apunta a una CCAA 01-19 y que las 19 están.

    Lanza ValueError si el mapa está incompleto o tiene códigos fuera de rango.
    """
    if len(provincia_a_ccaa) != NUMERO_PROVINCIAS:
        raise ValueError(
            f"El mapa provincia->CCAA debe tener {NUMERO_PROVINCIAS} provincias, "
            f"tiene {len(provincia_a_ccaa)}"
        )
    destinos = set(provincia_a_ccaa.values())
    if not destinos <= set(CODIGOS_CCAA):
        raise ValueError(f"Códigos de CCAA desconocidos: {sorted(destinos - set(CODIGOS_CCAA))}")
    if destinos != set(CODIGOS_CCAA):
        raise ValueError(f"Faltan CCAA en el mapa: {sorted(set(CODIGOS_CCAA) - destinos)}")


def asignar_cod_ccaa_ine(cod_provincia: pd.Series, provincia_a_ccaa: dict[str, str]) -> pd.Series:
    """Código INE de CCAA de cada código de provincia; ValueError si falta alguna."""
    desconocidas = sorted(set(cod_provincia.dropna()) - set(provincia_a_ccaa))
    if desconocidas:
        raise ValueError(f"Provincias sin CCAA en el mapa: {', '.join(desconocidas)}")
    return cod_provincia.map(provincia_a_ccaa).astype("str")
