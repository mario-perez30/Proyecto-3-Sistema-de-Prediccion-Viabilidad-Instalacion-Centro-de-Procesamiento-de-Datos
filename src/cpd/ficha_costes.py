"""CAPEX y OPEX de un municipio para la ficha del dashboard (sin streamlit).

Envuelve la API de :mod:`cpd.costes` para un solo municipio: configuración del CPD a partir del
panel lateral, rangos bajo-central-alto, desglose por partidas, avisos de encaje y OPEX año a
año con la banda del precio eléctrico (la incertidumbre que modela M3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from cpd.costes import (
    PRESETS,
    SUPUESTOS,
    ConfiguracionCPD,
    PresetTamano,
    Refrigeracion,
    Terreno,
    Tier,
    avisos_encaje,
    calcular_costes,
    derivar,
    serie_opex,
)
from cpd.costes.configuracion import DerivadosCPD
from cpd.costes.modelo import PARTIDAS_CAPEX, PARTIDAS_OPEX
from cpd.viabilidad import ParametrosCPD

ETIQUETA_PARTIDA: dict[str, str] = {
    "edificio": "Edificio e instalaciones",
    "conexion": "Conexión eléctrica",
    "suelo": "Suelo",
    "ti": "Equipos TI",
    "fv": "Fotovoltaica",
    "energia": "Energía",
    "agua": "Agua",
    "personal": "Personal",
    "mantenimiento": "Mantenimiento",
    "otros": "Otros",
    "alquiler": "Alquiler del suelo",
}
ETIQUETA_PRESET: dict[str, str] = {
    PresetTamano.EDGE.value: "Edge (1 MW)",
    PresetTamano.EMPRESA.value: "Empresa (10 MW)",
    PresetTamano.HYPERSCALE.value: "Hyperscale (100 MW)",
}
ETIQUETA_REFRIGERACION: dict[str, str] = {
    Refrigeracion.AIRE.value: "Aire",
    Refrigeracion.EVAPORATIVA.value: "Evaporativa",
    Refrigeracion.ADIABATICA.value: "Adiabática",
    Refrigeracion.INMERSION.value: "Inmersión",
}
ETIQUETA_TERRENO: dict[str, str] = {
    Terreno.COMPRA.value: "Compra",
    Terreno.ALQUILER.value: "Alquiler",
}
TIERS: tuple[str, ...] = tuple(t.value for t in Tier)
REFRIGERACIONES: tuple[str, ...] = tuple(r.value for r in Refrigeracion)
TERRENOS: tuple[str, ...] = tuple(t.value for t in Terreno)
PRESETS_DISPONIBLES: tuple[str, ...] = tuple(p.value for p in PresetTamano)


@dataclass(frozen=True)
class Rango:
    """Valor bajo, central y alto de una magnitud (escenarios de precio y de coste/MW)."""

    bajo: float
    central: float
    alto: float


@dataclass(frozen=True)
class CostesMunicipio:
    """CAPEX y OPEX de un municipio para un CPD concreto."""

    capex: Rango
    capex_partidas: dict[str, float]
    opex_anio1: Rango
    opex_partidas: dict[str, float]
    coste_vida_util: Rango
    co2_t_anio: float
    roi: float | None
    payback_anios: float | None
    avisos: list[str]
    datos_completos: bool
    serie_opex: pd.DataFrame  # anio, opex_total (central), opex_bajo, opex_alto
    energia_anio1: Rango  # coste de la energía del año 1 con los precios bajo y alto de M3
    consumo_mwh_anio: float  # energía total del CPD (TI x PUE real), red más fotovoltaica
    pue_real: float  # PUE nominal corregido por el clima del municipio
    agua_m3_anio: float
    dimensiones: DerivadosCPD  # parcela, edificio, racks, servidores y plantilla


def pue_de_refrigeracion(refrigeracion: str) -> float:
    """PUE nominal típico de un tipo de refrigeración (``SUPUESTOS.tipos_refrigeracion``)."""
    return SUPUESTOS.tipos_refrigeracion[Refrigeracion(refrigeracion)].pue_base


def valores_de_preset(preset: PresetTamano | str) -> dict[str, Any]:
    """Potencia, factor de carga, tier y refrigeración de un preset, listos para los widgets."""
    valores = PRESETS[PresetTamano(preset)]
    return {
        "potencia_it_mw": float(valores["potencia_it_mw"]),
        "factor_carga": float(valores["factor_carga"]),
        "tier": Tier(valores["tier"]).value,
        "refrigeracion": Refrigeracion(valores["refrigeracion"]).value,
    }


@dataclass(frozen=True)
class AjustesCostes:
    """Lo que el panel lateral añade a los parámetros de Mario (potencia, PUE, carga)."""

    tier: str
    refrigeracion: str
    terreno: str
    vida_util_anios: int
    escenario_crisis: bool
    ingreso_eur_kw_mes: float | None = None  # activa el ROI y el payback

    def configuracion(self, cpd: ParametrosCPD) -> ConfiguracionCPD:
        """``ConfiguracionCPD`` que une los parámetros de Mario con estos ajustes."""
        return ConfiguracionCPD(
            cpd=cpd,
            tier=Tier(self.tier),
            refrigeracion=Refrigeracion(self.refrigeracion),
            terreno=Terreno(self.terreno),
            vida_util_anios=int(self.vida_util_anios),
            escenario_crisis=bool(self.escenario_crisis),
            ingreso_eur_kw_mes=self.ingreso_eur_kw_mes,
        )


def _rango(fila: pd.Series, base: str) -> Rango:
    return Rango(float(fila[f"{base}_bajo"]), float(fila[base]), float(fila[f"{base}_alto"]))


def _opcional(fila: pd.Series, columna: str) -> float | None:
    if columna not in fila.index or not np.isfinite(fila[columna]):
        return None
    return float(fila[columna])


def _serie_con_bandas(
    indicadores: pd.DataFrame, config: ConfiguracionCPD, prevision: pd.DataFrame
) -> pd.DataFrame:
    """OPEX anual central con el OPEX de los precios bajo y alto de la previsión."""
    series = {
        nombre: serie_opex(indicadores, config, prevision.assign(prediccion=prevision[columna]))
        for nombre, columna in (
            ("central", "prediccion"),
            ("bajo", "inferior"),
            ("alto", "superior"),
        )
    }
    salida = series["central"][["anio_operacion", "anio", "opex_total"]].reset_index(drop=True)
    salida["opex_bajo"] = series["bajo"]["opex_total"].to_numpy()
    salida["opex_alto"] = series["alto"]["opex_total"].to_numpy()
    return salida


def calcular_ficha_costes(
    indicadores: pd.DataFrame, config: ConfiguracionCPD, prevision: pd.DataFrame
) -> CostesMunicipio:
    """Costes de un municipio.

    Args:
        indicadores: tabla de una sola fila (el municipio) con las columnas que pide
            :func:`cpd.costes.calcular_costes`.
        config: CPD a costear.
        prevision: previsión mensual de precio (:func:`cpd.costes.cargar_prevision`).
    """
    if len(indicadores) != 1:
        raise ValueError(f"Se esperaba un único municipio, no {len(indicadores)}")
    fila = calcular_costes(indicadores, config, prevision).iloc[0]
    serie = _serie_con_bandas(indicadores, config, prevision)
    return CostesMunicipio(
        capex=_rango(fila, "capex_total"),
        capex_partidas={p: float(fila[f"capex_{p}"]) for p in PARTIDAS_CAPEX},
        opex_anio1=_rango(fila, "opex_anio1"),
        opex_partidas={p: float(fila[f"opex_{p}"]) for p in PARTIDAS_OPEX},
        coste_vida_util=_rango(fila, "coste_total_vida_util"),
        co2_t_anio=float(fila["co2_t_anio"]),
        roi=_opcional(fila, "roi"),
        payback_anios=_opcional(fila, "payback_anios"),
        avisos=list(avisos_encaje(indicadores, config).iloc[0]),
        datos_completos=bool(fila["datos_completos"]),
        serie_opex=serie,
        energia_anio1=_energia_anio1(float(fila["opex_energia"]), serie),
        consumo_mwh_anio=_consumo_total_mwh(config, float(fila["pue_real"])),
        pue_real=float(fila["pue_real"]),
        agua_m3_anio=_agua_m3_anio(config, float(fila["wue_l_kwh"])),
        dimensiones=derivar(config),
    )


def _energia_anio1(central: float, serie: pd.DataFrame) -> Rango:
    """Energía del año 1 con los precios bajo y alto: lo único que cambia entre esas bandas."""
    anio1 = serie.iloc[0]
    return Rango(
        central + float(anio1["opex_bajo"] - anio1["opex_total"]),
        central,
        central + float(anio1["opex_alto"] - anio1["opex_total"]),
    )


def _energia_ti_mwh(config: ConfiguracionCPD) -> float:
    return config.potencia_it_mw * config.factor_carga * SUPUESTOS.horas_anio


def _consumo_total_mwh(config: ConfiguracionCPD, pue_real: float) -> float:
    return _energia_ti_mwh(config) * pue_real


def _agua_m3_anio(config: ConfiguracionCPD, wue_l_kwh: float) -> float:
    """MWh de TI x L/kWh = m³ (la misma cuenta que la partida de agua de M2)."""
    return _energia_ti_mwh(config) * wue_l_kwh
