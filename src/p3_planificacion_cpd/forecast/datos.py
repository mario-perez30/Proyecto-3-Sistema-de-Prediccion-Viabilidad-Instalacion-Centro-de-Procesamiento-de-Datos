"""Carga y agregación mensual del precio spot (serie objetivo de M3) y del PVPC (referencia)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from p3_planificacion_cpd import rutas


def agregar_mensual(diaria: pd.Series, min_cobertura: float) -> pd.Series:
    """Media mensual de una serie diaria, descartando los meses con poca cobertura.

    `diaria` tiene índice de fechas. Un mes se conserva si tiene al menos `min_cobertura` ×
    (días del mes) observaciones. El resultado tiene índice de primer día de mes (`MS`) y
    lanza ValueError si, tras descartar, quedan huecos entre meses.
    """
    if not 0 < min_cobertura <= 1:
        raise ValueError(f"min_cobertura debe estar en (0, 1], no {min_cobertura}")
    agrupada = diaria.dropna().groupby(diaria.dropna().index.to_period("M"))
    media = agrupada.mean()
    dias = agrupada.size()
    esperados = pd.Series(media.index.days_in_month, index=media.index)
    mensual = media[dias >= min_cobertura * esperados]
    mensual.index = mensual.index.to_timestamp()
    mensual.index.freq = None
    completo = pd.date_range(mensual.index.min(), mensual.index.max(), freq="MS")
    if len(completo) != len(mensual):
        raise ValueError("La serie mensual tiene meses intermedios sin datos suficientes")
    mensual = mensual.asfreq("MS")
    mensual.name = "precio_eur_mwh"
    return mensual


def cargar_precios_mensuales(cfg: dict[str, Any]) -> tuple[pd.Series, pd.Series]:
    """Devuelve (spot mensual, PVPC mensual) leídos de `data/bronze/` según la configuración."""
    datos = cfg["datos"]
    bruto = pd.read_parquet(rutas.BRONZE / datos["entrada"])
    bruto["fecha"] = pd.to_datetime(bruto["fecha"])

    def _serie(tipo: str) -> pd.Series:
        sub = bruto[bruto["tipo_precio"] == tipo]
        if sub.empty:
            raise ValueError(f"No hay filas de tipo '{tipo}' en {datos['entrada']}")
        diaria = sub.drop_duplicates("fecha").set_index("fecha")["precio_eur_mwh"].sort_index()
        return agregar_mensual(diaria, datos["min_cobertura_mes"])

    return _serie(datos["tipo_spot"]), _serie(datos["tipo_referencia"])
