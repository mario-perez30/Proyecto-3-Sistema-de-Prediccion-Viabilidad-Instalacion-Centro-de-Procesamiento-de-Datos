"""Avisos de encaje del CPD en cada municipio (umbrales en `config/costes.yaml`)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from p3_planificacion_cpd.costes.parametros import ParametrosCPD, SupuestosCostes
from p3_planificacion_cpd.enums import Refrigeracion

AVISO_CONEXION = "conexión eléctrica costosa"
AVISO_HIDRICO = "riesgo hídrico"
AVISO_SISMICO = "refuerzo sísmico"
AVISO_400KV = "subestación de 400 kV lejana"
REFRIGERACION_CON_AGUA = (Refrigeracion.EVAPORATIVA, Refrigeracion.ADIABATICA)


def avisos_encaje(
    indicadores: pd.DataFrame, params: ParametrosCPD, supuestos: SupuestosCostes
) -> pd.Series:
    """Lista de textos de aviso por municipio (índice de `indicadores`), vacía si no hay.

    - Conexión costosa: potencia >= umbral y subestación de >= 220 kV a más de la distancia umbral.
    - Riesgo hídrico: refrigeración evaporativa o adiabática y estrés hídrico >= umbral.
    - Subestación de 400 kV lejana: potencia >= umbral y la de 400 kV a más de la distancia umbral.
    - Refuerzo sísmico: aceleración básica >= umbral.
    """
    n = len(indicadores)
    potencia_alta = params.potencia_it_mw >= supuestos.avisos_potencia_conexion_mw
    conexion = (
        indicadores["dist_subestacion_220kv_km"].to_numpy() > supuestos.avisos_distancia_conexion_km
        if potencia_alta
        else np.zeros(n, dtype=bool)
    )
    usa_agua = params.refrigeracion in REFRIGERACION_CON_AGUA
    hidrico = (
        indicadores["estres_hidrico_score"].to_numpy() >= supuestos.avisos_estres_hidrico
        if usa_agua
        else np.zeros(n, dtype=bool)
    )
    sismico = indicadores["sismicidad_ab_g"].to_numpy() >= supuestos.avisos_sismicidad_g
    lejos_400kv = (
        indicadores["dist_subestacion_400kv_km"].to_numpy() > supuestos.avisos_distancia_400kv_km
        if params.potencia_it_mw >= supuestos.avisos_potencia_400kv_mw
        else np.zeros(n, dtype=bool)
    )
    reglas = (
        (AVISO_CONEXION, conexion),
        (AVISO_400KV, lejos_400kv),
        (AVISO_HIDRICO, hidrico),
        (AVISO_SISMICO, sismico),
    )
    listas = [[texto for texto, marca in reglas if marca[i]] for i in range(n)]
    return pd.Series(listas, index=indicadores.index, dtype=object)
