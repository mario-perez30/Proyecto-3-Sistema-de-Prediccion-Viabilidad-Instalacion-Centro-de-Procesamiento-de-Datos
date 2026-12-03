"""Incertidumbre de M2 por simulación (Monte Carlo) y análisis de sensibilidad.

Imita lo que hace Mario con sus previsiones (``cpd.models.series.bandas_de_error``): el rango
de una estimación no es un caso extremo elegido a mano sino un **intervalo de probabilidad**.
Cada simulación sortea:

* los supuestos de coste inciertos (``INCERTIDUMBRES``), con una distribución triangular entre
  un factor bajo y uno alto alrededor del valor central (moda = valor central);
* la trayectoria del precio eléctrico: un único ``z ~ N(0, 1)`` por simulación que desplaza
  todos los años hacia la banda inferior o superior de la previsión de Mario (que son sus
  percentiles 5 y 95, de ahí ``Z_90``). Un año caro tiende a venir con otros años caros.

El resultado son los percentiles 5, 50 y 95 por municipio. Antes, «bajo» y «alto» combinaban
a la vez todos los extremos optimistas o pesimistas, un caso que casi nunca ocurre. Con una
semilla fija el resultado es reproducible.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from cpd.costes import modelo
from cpd.costes.configuracion import ConfiguracionCPD
from cpd.costes.prevision import precios_por_escenario
from cpd.costes.supuestos import SUPUESTOS, SupuestosCostes

#: Factor multiplicativo (bajo, alto) de cada supuesto incierto; la moda es el valor central.
INCERTIDUMBRES: dict[str, tuple[float, float]] = {
    # Turner & Townsend (índice de coste de CPD 2025): los mercados europeos van de unos 8 a
    # 13 US$/W; Madrid, 10,0 US$/W.
    "coste_mw_base_eur": (0.80, 1.30),
    # Costes unitarios de red (posición, línea, transformación): ±30-50 % según trazado.
    "coste_posicion_eur": (0.70, 1.50),
    "coste_linea_eur_km": (0.70, 1.50),
    "sobrecoste_sin_400kv_eur": (0.70, 1.50),
    "coste_distribucion_eur": (0.70, 1.50),
    # Suelo industrial: entre un tercio y algo más de la mitad del urbano.
    "factor_industrial": (0.66, 1.20),
    # Mantenimiento del 1,5 al 4 % del CAPEX de edificio; otros (seguros, IBI) del 0,5 al 1,5 %.
    "mantenimiento_pct_capex": (0.75, 2.00),
    "otros_pct_capex": (0.50, 1.50),
    # Peajes y cargos de alta tensión: de 12 a 25 €/MWh según tarifa y periodo.
    "peajes_cargos_eur_mwh": (0.67, 1.40),
    # Plantilla: 0,6 a 1,5 personas por MW según automatización y escala.
    "fte_por_mw": (0.60, 1.50),
}
#: Las bandas de la previsión de Mario son los percentiles 5 y 95: z = 1,645 en una normal.
Z_90 = 1.6448536269514722
SIMULACIONES = 200
SEMILLA = 42
PERCENTILES = (5, 50, 95)
MAGNITUDES = ("capex_total", "opex_anio1", "coste_total_vida_util")


def trayectoria_precio(precios: dict[str, np.ndarray], z: float) -> np.ndarray:
    """Precio anual de una simulación: la central desplazada ``z`` hacia la banda inferior o
    superior (``z = ±1,645`` coincide con ellas). Nunca negativo."""
    hacia = precios["alto"] - precios["central"] if z >= 0 else precios["central"] - precios["bajo"]
    return np.maximum(precios["central"] + z / Z_90 * hacia, 0.0)


def _precios(prevision: pd.DataFrame, config: ConfiguracionCPD, s: SupuestosCostes):
    if config.escenario_crisis:
        return precios_por_escenario(
            prevision, config.vida_util_anios, s.precio_crisis_eur_mwh, s.anios_crisis
        )
    return precios_por_escenario(prevision, config.vida_util_anios)


def _evaluar(
    indicadores: pd.DataFrame,
    config: ConfiguracionCPD,
    s: SupuestosCostes,
    precio: np.ndarray,
) -> dict[str, np.ndarray]:
    """CAPEX, OPEX del año 1 y coste de vida útil (por municipio) con unos supuestos dados."""
    m = modelo._preparar_municipios(indicadores, config, s)
    esc = modelo._escenario(config, s, m, 1.0, precio)
    return {
        "capex_total": esc.capex_total,
        "opex_anio1": esc.opex_total[:, 0],
        "coste_total_vida_util": esc.capex_total + esc.opex_total.sum(axis=1),
    }


def simular(
    indicadores: pd.DataFrame,
    config: ConfiguracionCPD,
    prevision: pd.DataFrame,
    simulaciones: int = SIMULACIONES,
    semilla: int = SEMILLA,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> dict[str, np.ndarray]:
    """Matrices ``(simulaciones, municipios)`` de cada magnitud de ``MAGNITUDES``."""
    if simulaciones < 1:
        raise ValueError("Hace falta al menos una simulación")
    rng = np.random.default_rng(semilla)
    precios = _precios(prevision, config, supuestos)
    resultados = {nombre: [] for nombre in MAGNITUDES}
    for _ in range(simulaciones):
        cambios = {
            nombre: getattr(supuestos, nombre) * rng.triangular(bajo, 1.0, alto)
            for nombre, (bajo, alto) in INCERTIDUMBRES.items()
        }
        precio = trayectoria_precio(precios, float(rng.standard_normal()))
        for nombre, valores in _evaluar(
            indicadores, config, replace(supuestos, **cambios), precio
        ).items():
            resultados[nombre].append(valores)
    return {nombre: np.vstack(valores) for nombre, valores in resultados.items()}


def percentiles(
    indicadores: pd.DataFrame,
    config: ConfiguracionCPD,
    prevision: pd.DataFrame,
    simulaciones: int = SIMULACIONES,
    semilla: int = SEMILLA,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> pd.DataFrame:
    """Percentiles 5, 50 y 95 por municipio: columnas ``<magnitud>_p05``, ``_p50`` y ``_p95``."""
    muestras = simular(indicadores, config, prevision, simulaciones, semilla, supuestos)
    tabla = {"codigo_ine": indicadores["codigo_ine"].to_numpy()}
    for nombre, matriz in muestras.items():
        for p, valores in zip(PERCENTILES, np.percentile(matriz, PERCENTILES, axis=0), strict=True):
            tabla[f"{nombre}_p{p:02d}"] = valores
    return pd.DataFrame(tabla)


def sensibilidad(
    indicadores: pd.DataFrame,
    config: ConfiguracionCPD,
    prevision: pd.DataFrame,
    magnitud: str = "coste_total_vida_util",
    supuestos: SupuestosCostes = SUPUESTOS,
) -> pd.DataFrame:
    """Gráfico de tornado: efecto de llevar cada supuesto a su extremo con el resto central.

    Devuelve una fila por supuesto (y el precio eléctrico, con sus bandas de Mario) con la
    mediana de ``magnitud`` entre los municipios en el extremo bajo y alto, ordenada de mayor
    a menor oscilación.
    """
    precios = _precios(prevision, config, supuestos)
    central = float(
        np.nanmedian(_evaluar(indicadores, config, supuestos, precios["central"])[magnitud])
    )
    filas = []
    for nombre, (bajo, alto) in INCERTIDUMBRES.items():
        valores = [
            float(
                np.nanmedian(
                    _evaluar(
                        indicadores,
                        config,
                        replace(supuestos, **{nombre: getattr(supuestos, nombre) * factor}),
                        precios["central"],
                    )[magnitud]
                )
            )
            for factor in (bajo, alto)
        ]
        filas.append((nombre, *valores))
    precio = [
        float(np.nanmedian(_evaluar(indicadores, config, supuestos, precios[e])[magnitud]))
        for e in ("bajo", "alto")
    ]
    filas.append(("precio_electrico", *precio))
    tabla = pd.DataFrame(filas, columns=["supuesto", "extremo_bajo", "extremo_alto"])
    tabla["central"] = central
    tabla["oscilacion"] = (tabla["extremo_alto"] - tabla["extremo_bajo"]).abs()
    return tabla.sort_values("oscilacion", ascending=False).reset_index(drop=True)
