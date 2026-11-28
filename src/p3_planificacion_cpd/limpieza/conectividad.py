"""Conectividad por municipio (cobertura de banda ancha, último año disponible).

Las fuentes dan fracciones 0-1 que se recortan a ``rango``. El código ``48916`` no existe en el
mapa municipal y se descarta (ver ``codigos_descartar``).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from p3_planificacion_cpd.limpieza.comun import ultimo_anio_por, validar_columnas

COLUMNAS_COBERTURA = ["cod_ine", "anio", "pct_ftth", "pct_100mbps", "pct_1gbps"]
MAPA_COLUMNAS = {
    "pct_ftth": "cobertura_ftth",
    "pct_100mbps": "cobertura_100mbps",
    "pct_1gbps": "cobertura_1gbps",
}


def cobertura_por_municipio(
    cobertura: pd.DataFrame, codigos_municipales: pd.Series, cfg: dict[str, Any]
) -> tuple[pd.DataFrame, list[str]]:
    """Cobertura FTTH, 100 Mbps y 1 Gbps del último año por ``cod_ine``, recortada a [0, 1].

    Devuelve la tabla y la lista de códigos descartados por no existir en el mapa municipal.
    Los municipios sin dato quedan a NaN.
    """
    validar_columnas(cobertura, COLUMNAS_COBERTURA, "cobertura")
    descartados = sorted(set(cobertura["cod_ine"]) - set(codigos_municipales))
    filtrada = cobertura[~cobertura["cod_ine"].isin(cfg["codigos_descartar"])]
    filtrada = filtrada[filtrada["cod_ine"].isin(codigos_municipales)]
    ultimo = ultimo_anio_por(filtrada, "cod_ine")
    minimo, maximo = cfg["rango"]
    salida = ultimo[["cod_ine", *MAPA_COLUMNAS]].rename(columns=MAPA_COLUMNAS)
    for columna in MAPA_COLUMNAS.values():
        salida[columna] = salida[columna].clip(lower=minimo, upper=maximo)
    return salida.reset_index(drop=True), descartados
