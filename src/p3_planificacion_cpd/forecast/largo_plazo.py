"""Previsión a largo plazo: el modelo elegido converge a un nivel anclado y las bandas se abren.

El SARIMA o el ETS solos no sostienen 10-15 años: o se vuelven una constante o extrapolan la
tendencia. Aquí el modelo manda los primeros meses (peso lineal decreciente) y el resto
converge a `nivel de largo plazo × índice estacional`. Las bandas salen de los errores del
backtesting en los años 1 y 2 y se ensanchan hasta la dispersión histórica de los precios anuales.
"""

from __future__ import annotations

from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd

MESES_ANIO = 12
COLUMNAS_ANUAL = ["anio", "precio_central_eur_mwh", "precio_bajo_eur_mwh", "precio_alto_eur_mwh"]


def _anios_crisis(cfg: dict[str, Any]) -> set[int]:
    """Años naturales que toca la crisis (de `inicio` a `fin`, ambos incluidos)."""
    inicio, fin = pd.Timestamp(cfg["crisis"]["inicio"]), pd.Timestamp(cfg["crisis"]["fin"])
    return set(range(inicio.year, fin.year + 1))


def anios_completos(serie: pd.Series) -> list[int]:
    """Años naturales con los 12 meses presentes en la serie."""
    cuenta = serie.groupby(serie.index.year).size()
    return [int(anio) for anio, n in cuenta.items() if n == MESES_ANIO]


def indice_estacional(serie: pd.Series, anios_excluidos: set[int]) -> pd.Series:
    """Índice estacional multiplicativo por mes (1-12), normalizado a media 1.

    Cada mes se divide entre la media de su año, así se separa la estacionalidad del nivel;
    se usan solo años completos que no estén en `anios_excluidos`.
    """
    anios = [a for a in anios_completos(serie) if a not in anios_excluidos]
    if not anios:
        raise ValueError("No hay años completos fuera de la crisis para el índice estacional")
    sub = serie[serie.index.year.isin(anios)]
    relativo = sub / sub.groupby(sub.index.year).transform("mean")
    indice = relativo.groupby(relativo.index.month).mean()
    return indice / indice.mean()


def nivel_largo_plazo(serie: pd.Series, indice: pd.Series, periodos: list[list[str]]) -> float:
    """Media del precio desestacionalizado (EUR/MWh) en los `periodos` [inicio, fin] dados."""
    desestacionalizado = serie / serie.index.month.map(indice).to_numpy()
    partes = [
        desestacionalizado[(desestacionalizado.index >= inicio) & (desestacionalizado.index <= fin)]
        for inicio, fin in periodos
    ]
    todo = pd.concat(partes)
    if todo.empty:
        raise ValueError("Los periodos del nivel de largo plazo no contienen datos")
    return float(todo.mean())


def peso_modelo(horizontes: np.ndarray, meses_convergencia: int) -> np.ndarray:
    """Peso del modelo: 1 en h=0 y baja linealmente hasta 0 en h=`meses_convergencia`."""
    return np.clip(1.0 - np.asarray(horizontes, float) / meses_convergencia, 0.0, 1.0)


def anclar_prevision(
    prevision_modelo: pd.Series,
    ultimo_mes: pd.Timestamp,
    nivel: float,
    indice: pd.Series,
    cfg: dict[str, Any],
) -> pd.Series:
    """Mensual central: mezcla en logaritmos del modelo y del ancla `nivel × índice`.

    Cubre desde el mes siguiente a `ultimo_mes` hasta diciembre del último año de la
    previsión. Donde el modelo no llega (o su peso es 0) vale solo el ancla.
    """
    lp = cfg["largo_plazo"]
    fin = pd.Timestamp(year=lp["primer_anio"] + lp["anios"] - 1, month=12, day=1)
    fechas = pd.date_range(ultimo_mes + pd.offsets.MonthBegin(1), fin, freq="MS")
    horizonte = np.arange(1, len(fechas) + 1)
    ancla = nivel * indice.reindex(fechas.month).to_numpy()
    peso = peso_modelo(horizonte, lp["meses_convergencia"])
    modelo = prevision_modelo.reindex(fechas)
    peso = np.where(modelo.isna().to_numpy(), 0.0, peso)
    log_modelo = np.log(modelo.fillna(1.0).to_numpy())
    log_central = peso * log_modelo + (1.0 - peso) * np.log(ancla)
    return pd.Series(np.exp(log_central), index=fechas, name="precio_central_eur_mwh")


def dispersion_anual_historica(serie: pd.Series) -> float:
    """Desviación típica del log de la media anual (años completos, crisis incluida)."""
    completos = serie[serie.index.year.isin(anios_completos(serie))]
    anual = completos.groupby(completos.index.year).mean()
    return float(np.log(anual).std(ddof=1))


def sigma_por_anio(
    errores_anuales: dict[int, np.ndarray], sigma_historica: float, cfg: dict[str, Any]
) -> np.ndarray:
    """Dispersión logarítmica (σ) de la media anual para cada año de previsión.

    Años 1 y 2: raíz del error cuadrático medio del backtesting (media de 12 meses). Del año 2
    al `anios_convergencia_sigma`: interpolación lineal hasta `sigma_historica`; después
    constante. Los años 1 y 2 se acotan por `sigma_historica` y σ no decrece con el horizonte.
    """
    lp = cfg["largo_plazo"]
    rms = {anio: float(np.sqrt(np.mean(err**2))) for anio, err in errores_anuales.items()}
    if 1 not in rms:
        raise ValueError("El backtesting no tiene orígenes con los 12 primeros meses observados")
    # Tope: el error de un modelo no puede dar una banda más ancha que la dispersión histórica
    # (que ya incluye la crisis); si no, el mismo episodio se contaría dos veces.
    sigma_1 = min(rms[1], sigma_historica)
    sigma_2 = max(sigma_1, min(rms.get(2, rms[1]), sigma_historica))  # no decrece
    destino = lp["anios_convergencia_sigma"]
    sigma = np.empty(lp["anios"])
    for k in range(1, lp["anios"] + 1):
        if k == 1:
            sigma[0] = sigma_1
        elif k == 2:
            sigma[1] = sigma_2
        elif k >= destino:
            sigma[k - 1] = sigma_historica
        else:
            fraccion = (k - 2) / (destino - 2)
            sigma[k - 1] = sigma_2 + (sigma_historica - sigma_2) * fraccion
    return np.maximum.accumulate(sigma)


def construir_prevision(
    central_mensual: pd.Series, sigma: np.ndarray, cfg: dict[str, Any]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tablas anual y mensual con precio central y bandas bajo/alto.

    Anual: media de los 12 meses del año; bajo y alto = central × exp(∓ z·σ_k), con z del
    intervalo central de probabilidad `intervalo`. Mensual: el central mensual con el mismo
    factor que su año (las bandas mensuales no recogen el ruido de cada mes) e incluye los
    meses previos al primer año; quien necesite solo el contrato anual usa la tabla anual.
    """
    lp = cfg["largo_plazo"]
    z = NormalDist().inv_cdf(0.5 + lp["intervalo"] / 2)
    primer = lp["primer_anio"]
    anios = np.arange(primer, primer + lp["anios"])
    factor = pd.Series(np.exp(z * sigma), index=anios)
    en_prevision = central_mensual[central_mensual.index.year >= primer]
    central = en_prevision.groupby(en_prevision.index.year).mean().reindex(anios)
    anual = pd.DataFrame(
        {
            "anio": anios.astype(int),
            "precio_central_eur_mwh": central.to_numpy(float),
            "precio_bajo_eur_mwh": (central / factor).to_numpy(float),
            "precio_alto_eur_mwh": (central * factor).to_numpy(float),
        }
    )[COLUMNAS_ANUAL]
    # Los meses anteriores al primer año (p. ej. diciembre de 2026) usan el factor del año 1.
    factor_mes = factor.reindex(central_mensual.index.year).bfill().to_numpy()
    mensual = pd.DataFrame(
        {
            "fecha": central_mensual.index,
            "precio_central_eur_mwh": central_mensual.to_numpy(float),
            "precio_bajo_eur_mwh": central_mensual.to_numpy(float) / factor_mes,
            "precio_alto_eur_mwh": central_mensual.to_numpy(float) * factor_mes,
        }
    ).reset_index(drop=True)
    return anual, mensual
