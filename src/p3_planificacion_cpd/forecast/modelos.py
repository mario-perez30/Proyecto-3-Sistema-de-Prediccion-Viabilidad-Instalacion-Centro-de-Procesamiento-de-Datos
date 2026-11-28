"""Modelos de previsión mensual del precio. Todos son funciones puras.

Firma común: ``f(entrenamiento, horizonte, cfg) -> pd.Series``. `entrenamiento` es la serie
mensual (índice `MS`) disponible hasta el origen; el resultado tiene `horizonte` meses
posteriores al último. Cada ajuste usa solo `entrenamiento`: no hay estado entre llamadas.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

MESES_ANIO = 12
Modelo = Callable[[pd.Series, int, dict[str, Any]], pd.Series]


def fechas_futuras(entrenamiento: pd.Series, horizonte: int) -> pd.DatetimeIndex:
    """Los `horizonte` primeros días de mes posteriores al último de `entrenamiento`."""
    if horizonte < 1:
        raise ValueError(f"El horizonte debe ser ≥ 1, no {horizonte}")
    inicio = entrenamiento.index[-1] + pd.offsets.MonthBegin(1)
    return pd.date_range(inicio, periods=horizonte, freq="MS")


def _validar_positiva(entrenamiento: pd.Series) -> None:
    """Los modelos en logaritmos exigen precios estrictamente positivos."""
    if (entrenamiento <= 0).any():
        raise ValueError("Los modelos en log-precio exigen precios mensuales > 0")


def pronostico_media(entrenamiento: pd.Series, horizonte: int, cfg: dict[str, Any]) -> pd.Series:
    """Media histórica del entrenamiento repetida en todo el horizonte."""
    return pd.Series(entrenamiento.mean(), index=fechas_futuras(entrenamiento, horizonte))


def pronostico_naive(entrenamiento: pd.Series, horizonte: int, cfg: dict[str, Any]) -> pd.Series:
    """Naïve: el último valor observado se repite en todo el horizonte."""
    return pd.Series(entrenamiento.iloc[-1], index=fechas_futuras(entrenamiento, horizonte))


def pronostico_naive_estacional(
    entrenamiento: pd.Series, horizonte: int, cfg: dict[str, Any]
) -> pd.Series:
    """Naïve estacional: cada mes futuro repite el mismo mes del último año observado."""
    if len(entrenamiento) < MESES_ANIO:
        raise ValueError("El naïve estacional necesita al menos 12 meses de entrenamiento")
    ultimo_anio = entrenamiento.iloc[-MESES_ANIO:].to_numpy()
    valores = np.resize(ultimo_anio, horizonte)  # el bloque de 12 se repite de forma cíclica
    return pd.Series(valores, index=fechas_futuras(entrenamiento, horizonte))


def pronostico_ets(entrenamiento: pd.Series, horizonte: int, cfg: dict[str, Any]) -> pd.Series:
    """Holt-Winters sobre log-precio: tendencia amortiguada y estacionalidad de 12 meses."""
    _validar_positiva(entrenamiento)
    par = cfg["modelos"]["ets"]
    modelo = ExponentialSmoothing(
        np.log(entrenamiento.to_numpy()),
        trend=par["tendencia"],
        damped_trend=par["amortiguada"],
        seasonal=par["estacionalidad"],
        seasonal_periods=par["periodo"],
        initialization_method=par["inicializacion"],
    )
    with warnings.catch_warnings():
        # Los avisos de convergencia del optimizador no cambian el resultado; no deben
        # llenar el registro en cada origen del backtesting.
        warnings.simplefilter("ignore", ConvergenceWarning)
        ajuste = modelo.fit()
    prevision = np.exp(ajuste.forecast(horizonte))
    return pd.Series(prevision, index=fechas_futuras(entrenamiento, horizonte))


def _ajustar_sarima(
    log_precio: pd.Series, orden: list[int], orden_estacional: list[int], tendencia: str
) -> Any:
    """Ajusta un SARIMAX estacionario sobre log-precio y devuelve el resultado."""
    modelo = SARIMAX(
        np.asarray(log_precio, dtype=float),
        order=tuple(orden),
        seasonal_order=tuple(orden_estacional),
        trend=tendencia,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # EstimationWarning de valores iniciales y convergencia
        return modelo.fit(disp=False)


def pronostico_sarima(entrenamiento: pd.Series, horizonte: int, cfg: dict[str, Any]) -> pd.Series:
    """SARIMA(p,d,q)(P,D,Q)12 sobre log-precio, con el orden de `config/forecast.yaml`."""
    _validar_positiva(entrenamiento)
    par = cfg["modelos"]["sarima"]
    ajuste = _ajustar_sarima(
        np.log(entrenamiento), par["orden"], par["orden_estacional"], par["tendencia"]
    )
    prevision = np.exp(ajuste.forecast(horizonte))
    return pd.Series(prevision, index=fechas_futuras(entrenamiento, horizonte))


def aic_sarima_candidatas(entrenamiento: pd.Series, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """AIC de cada orden candidato sobre `entrenamiento` (log-precio), de menor a mayor."""
    _validar_positiva(entrenamiento)
    par = cfg["modelos"]["sarima"]
    filas = []
    for cand in par["candidatas"]:
        ajuste = _ajustar_sarima(
            np.log(entrenamiento), cand["orden"], cand["orden_estacional"], par["tendencia"]
        )
        filas.append(
            {
                "orden": cand["orden"],
                "orden_estacional": cand["orden_estacional"],
                "aic": float(ajuste.aic),
            }
        )
    return sorted(filas, key=lambda fila: fila["aic"])


def ajustar_reversion(entrenamiento: pd.Series, phi_max: float) -> dict[str, Any]:
    """Estima nivel, estacionalidad mensual y phi del modelo de reversión sobre log-precio.

    log p_t = mu + s_mes + x_t, con x_t = phi · x_{t-1} + e_t. `mu` es la media del log-precio
    del entrenamiento y `s_mes` la desviación media de cada mes respecto a `mu`.
    """
    _validar_positiva(entrenamiento)
    log_precio = np.log(entrenamiento)
    mu = float(log_precio.mean())
    estacional = (log_precio - mu).groupby(log_precio.index.month).mean()
    desviacion = log_precio - mu - log_precio.index.month.map(estacional).to_numpy()
    previo = desviacion.to_numpy()[:-1]
    actual = desviacion.to_numpy()[1:]
    phi = float(np.clip(previo @ actual / (previo @ previo), 0.0, phi_max))
    residuos = actual - phi * previo
    return {
        "mu": mu,
        "estacional": {int(mes): float(valor) for mes, valor in estacional.items()},
        "phi": phi,
        "sigma": float(residuos.std(ddof=1)),
        "ultima_desviacion": float(desviacion.iloc[-1]),
    }


def pronostico_reversion(
    entrenamiento: pd.Series, horizonte: int, cfg: dict[str, Any]
) -> pd.Series:
    """Reversión a la media en log-precio: la desviación del último mes decae como phi^h."""
    par = ajustar_reversion(entrenamiento, cfg["modelos"]["reversion"]["phi_max"])
    fechas = fechas_futuras(entrenamiento, horizonte)
    pasos = np.arange(1, horizonte + 1)
    estacional = np.array([par["estacional"][mes] for mes in fechas.month])
    log_prevision = par["mu"] + estacional + par["phi"] ** pasos * par["ultima_desviacion"]
    return pd.Series(np.exp(log_prevision), index=fechas)


MODELOS: dict[str, Modelo] = {
    "media": pronostico_media,
    "naive": pronostico_naive,
    "naive_estacional": pronostico_naive_estacional,
    "ets": pronostico_ets,
    "sarima": pronostico_sarima,
    "reversion": pronostico_reversion,
}
