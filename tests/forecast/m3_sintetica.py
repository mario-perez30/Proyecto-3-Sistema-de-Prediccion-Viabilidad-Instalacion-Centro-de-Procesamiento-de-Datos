"""Serie mensual sintética de M3 con estacionalidad conocida (se importa desde los tests)."""

import numpy as np
import pandas as pd

AMPLITUD_ESTACIONAL = 0.3
NIVEL_BASE = 60.0


def serie_sintetica(
    inicio: str = "2014-01-01", meses: int = 156, ruido: float = 0.0, semilla: int = 0
) -> pd.Series:
    """Precio mensual positivo: nivel constante × estacionalidad senoidal en log × ruido."""
    indice = pd.date_range(inicio, periods=meses, freq="MS")
    fase = 2 * np.pi * (indice.month - 1) / 12
    log_precio = np.log(NIVEL_BASE) + AMPLITUD_ESTACIONAL * np.sin(fase)
    log_precio = log_precio + np.random.default_rng(semilla).normal(0, ruido, meses)
    return pd.Series(np.exp(log_precio), index=indice, name="precio_eur_mwh")
