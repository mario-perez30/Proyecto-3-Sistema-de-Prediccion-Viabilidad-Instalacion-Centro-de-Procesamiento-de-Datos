"""Porcentaje de generación eléctrica renovable de cada comunidad autónoma (Red Eléctrica, REData).

Un CPD con compromisos de sostenibilidad prefiere una región cuyo mix eléctrico sea renovable.
El widget ``generacion/evolucion-renovable-no-renovable`` de la API REData da, para un año y un
sistema eléctrico, la generación renovable y la no renovable en MWh; el porcentaje es
``renovable / (renovable + no renovable)``.

Se piden los últimos años completos (``ANIOS_HISTORICO``) de las 17 comunidades más Ceuta y
Melilla con el cliente de ``ree_client`` (caché en ``data/raw/ree``: un año cerrado no se vuelve a
pedir) y se guarda, por comunidad, el último año con dato. Genera
``data/processed/renovables_ccaa.parquet`` con ``codigo_ccaa`` (código de letras de ``municipios``),
``anio`` y ``pct_renovable`` (fracción 0-1).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import pandas as pd

from cpd import config
from cpd.etl.municipios import CCAA_INE
from cpd.etl.ree_client import REEClient, REEError, hoy, respuesta_a_dataframe

log = logging.getLogger(__name__)

RECURSO = "generacion/evolucion-renovable-no-renovable"
#: Años completos anteriores al actual que se piden (si el último falla, sirve el anterior).
ANIOS_HISTORICO = 3
SERIE_RENOVABLE = "Renovable"
SERIE_NO_RENOVABLE = "No renovable"

#: Código de la comunidad → (``geo_limit``, ``geo_id``) de REData para ``geo_trunc=electric_system``.
#: Ceuta y Melilla se piden por su sistema eléctrico: la CCAA 12 de la API devuelve lo mismo que
#: Ceuta. Los identificadores se contrastaron con el perfil de generación de cada región.
AMBITOS_REE: dict[str, tuple[str, int]] = {
    "AN": ("ccaa", 4),
    "AR": ("ccaa", 5),
    "CB": ("ccaa", 6),
    "CM": ("ccaa", 7),
    "CL": ("ccaa", 8),
    "CT": ("ccaa", 9),
    "PV": ("ccaa", 10),
    "AS": ("ccaa", 11),
    "MD": ("ccaa", 13),
    "NC": ("ccaa", 14),
    "VC": ("ccaa", 15),
    "EX": ("ccaa", 16),
    "GA": ("ccaa", 17),
    "IB": ("ccaa", 18),
    "CN": ("ccaa", 19),
    "RI": ("ccaa", 20),
    "MC": ("ccaa", 21),
    "CE": ("ceuta", 8744),
    "ML": ("melilla", 8745),
}


def codigos_ccaa() -> list[str]:
    """Códigos de letras de las 19 comunidades y ciudades autónomas (los de ``CCAA_INE``)."""
    return [codigo for codigo, _nombre in CCAA_INE.values()]


def pct_renovable_anual(respuesta: dict) -> float:
    """Fracción renovable (0-1) de una respuesta anual de REData; NaN si no hay generación.

    Lanza ``ValueError`` si falta la serie «Renovable» o la «No renovable».
    """
    tabla = respuesta_a_dataframe(respuesta)
    totales = tabla.groupby("serie")["valor"].sum()
    for serie in (SERIE_RENOVABLE, SERIE_NO_RENOVABLE):
        if serie not in totales:
            raise ValueError(f"Falta la serie '{serie}' en la respuesta de REData")
    total = totales[SERIE_RENOVABLE] + totales[SERIE_NO_RENOVABLE]
    return float(totales[SERIE_RENOVABLE] / total) if total else float("nan")


def descargar_renovables(cliente: REEClient, anios: list[int]) -> pd.DataFrame:
    """Pide (o lee de la caché) cada comunidad y año: ``codigo_ccaa | anio | pct_renovable``.

    Los años sin respuesta (error de la API) se omiten con un aviso; ``ejecutar`` comprueba
    después que cada comunidad tenga al menos un año.
    """
    filas = []
    for codigo, (geo_limit, geo_id) in AMBITOS_REE.items():
        for anio in anios:
            parametros = {"geo_trunc": "electric_system", "geo_limit": geo_limit, "geo_ids": geo_id}
            try:
                respuesta = cliente.consultar(
                    RECURSO,
                    date(anio, 1, 1),
                    date(anio, 12, 31),
                    "year",
                    parametros,
                    clave=f"{codigo}_{anio}",
                )
                pct = pct_renovable_anual(respuesta)
            except (REEError, ValueError) as error:
                log.warning("Sin renovables de %s en %s: %s", codigo, anio, error)
                continue
            filas.append({"codigo_ccaa": codigo, "anio": anio, "pct_renovable": pct})
    return pd.DataFrame(filas, columns=["codigo_ccaa", "anio", "pct_renovable"])


def ultimo_anio(renovables: pd.DataFrame) -> pd.DataFrame:
    """Una fila por comunidad: la del año más reciente con porcentaje."""
    con_dato = renovables.dropna(subset=["pct_renovable"])
    ultimo = con_dato.sort_values("anio", kind="stable").groupby("codigo_ccaa").tail(1)
    return ultimo.sort_values("codigo_ccaa").reset_index(drop=True)


@dataclass
class ResumenRenovables:
    ccaa: int
    anio_minimo: int
    anio_maximo: int
    pct_minimo: float
    pct_maximo: float
    ccaa_minima: str
    ccaa_maxima: str


def ejecutar(cliente: REEClient | None = None) -> ResumenRenovables:
    """Descarga (si hace falta) y guarda ``data/processed/renovables_ccaa.parquet``.

    Lanza ``RuntimeError`` si alguna de las 19 comunidades se queda sin ningún año con dato.
    """
    config.asegurar_directorios()
    cliente = cliente or REEClient()
    anios = list(range(hoy().year - ANIOS_HISTORICO, hoy().year))
    tabla = ultimo_anio(descargar_renovables(cliente, anios))
    faltan = sorted(set(codigos_ccaa()) - set(tabla["codigo_ccaa"]))
    if faltan:
        raise RuntimeError(f"REData no ha dado renovables para: {', '.join(faltan)}")
    tabla.to_parquet(config.PROCESSED_DIR / "renovables_ccaa.parquet", index=False)
    mejor, peor = tabla["pct_renovable"].idxmax(), tabla["pct_renovable"].idxmin()
    return ResumenRenovables(
        ccaa=len(tabla),
        anio_minimo=int(tabla["anio"].min()),
        anio_maximo=int(tabla["anio"].max()),
        pct_minimo=round(float(tabla.loc[peor, "pct_renovable"]), 4),
        pct_maximo=round(float(tabla.loc[mejor, "pct_renovable"]), 4),
        ccaa_minima=str(tabla.loc[peor, "codigo_ccaa"]),
        ccaa_maxima=str(tabla.loc[mejor, "codigo_ccaa"]),
    )
