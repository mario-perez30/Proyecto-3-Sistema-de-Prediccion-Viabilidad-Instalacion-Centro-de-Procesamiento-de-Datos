"""Avisos de encaje del CPD en cada municipio (umbrales en ``SupuestosCostes``)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from cpd.costes.configuracion import ConfiguracionCPD
from cpd.costes.supuestos import SUPUESTOS, SupuestosCostes
from cpd.costes.tipos import Refrigeracion

AVISO_CONEXION = "conexión eléctrica costosa"
AVISO_HIDRICO = "riesgo hídrico"
AVISO_SISMICO = "refuerzo sísmico"
AVISO_400KV = "subestación de 400 kV lejana"
REFRIGERACION_CON_AGUA = (Refrigeracion.EVAPORATIVA, Refrigeracion.ADIABATICA)


def _si(activo: bool, condicion: np.ndarray) -> np.ndarray:
    """La condición si la regla aplica a este CPD; si no, ningún municipio."""
    return condicion if activo else np.zeros(len(condicion), dtype=bool)


def avisos_encaje(
    indicadores: pd.DataFrame,
    config: ConfiguracionCPD,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> pd.Series:
    """Lista de textos de aviso por municipio (índice de ``indicadores``), vacía si no hay.

    - Conexión costosa: potencia >= umbral y subestación de >= 220 kV a más de la distancia umbral.
    - Riesgo hídrico: refrigeración evaporativa o adiabática y estrés hídrico >= umbral.
    - Subestación de 400 kV lejana: potencia >= umbral y la de 400 kV a más de la distancia umbral.
    - Refuerzo sísmico: aceleración básica >= umbral.

    Un dato ausente (NaN) no genera aviso.
    """
    potencia = config.potencia_it_mw
    dist_220 = indicadores["dist_subestacion_220kv_km"].to_numpy(dtype=float)
    dist_400 = indicadores["dist_subestacion_400kv_km"].to_numpy(dtype=float)
    estres = indicadores["estres_hidrico_score"].to_numpy(dtype=float)
    sismo = indicadores["sismicidad_ab_g"].to_numpy(dtype=float)
    # Las comparaciones con NaN dan False, así que un dato ausente no activa ningún aviso.
    reglas = (
        (
            AVISO_CONEXION,
            _si(
                potencia >= supuestos.avisos_potencia_conexion_mw,
                dist_220 > supuestos.avisos_distancia_conexion_km,
            ),
        ),
        (
            AVISO_400KV,
            _si(
                potencia >= supuestos.avisos_potencia_400kv_mw,
                dist_400 > supuestos.avisos_distancia_400kv_km,
            ),
        ),
        (
            AVISO_HIDRICO,
            _si(
                config.refrigeracion in REFRIGERACION_CON_AGUA,
                estres >= supuestos.avisos_estres_hidrico,
            ),
        ),
        (AVISO_SISMICO, sismo >= supuestos.avisos_sismicidad_g),
    )
    listas = [[texto for texto, marca in reglas if marca[i]] for i in range(len(indicadores))]
    return pd.Series(listas, index=indicadores.index, dtype=object)
