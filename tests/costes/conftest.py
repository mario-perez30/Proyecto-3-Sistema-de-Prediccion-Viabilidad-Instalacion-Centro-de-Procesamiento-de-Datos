"""Fixtures de M2: supuestos con números redondos para poder calcular a mano cada partida."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
import pytest

from cpd.costes.supuestos import (
    SUPUESTOS,
    SupuestosCostes,
    TipoRefrigeracion,
    TramosFactor,
)
from cpd.costes.tipos import Refrigeracion, Tier

GDR_NEUTRO = 100.0  # coincide con `grados_dia_referencia` de los supuestos redondos


def supuestos_redondos() -> SupuestosCostes:
    """Supuestos con números redondos pensados para el cálculo manual."""
    return replace(
        SUPUESTOS,
        horas_anio=1000,
        tasa_descuento=0.10,
        ipc_anual=0.10,
        parcela_m2_por_mw=1000,
        edificio_m2_por_mw=500,
        servidores_por_rack=10,
        fte_por_mw=2.0,
        fte_minimo=3,
        grados_dia_referencia=GDR_NEUTRO,
        grados_dia_por_grado_c=10.0,
        tipos_refrigeracion={
            Refrigeracion.AIRE: TipoRefrigeracion(1.5, 0.01, 0.0, 0.0, 10),
            Refrigeracion.EVAPORATIVA: TipoRefrigeracion(1.2, 0.01, 2.0, 0.1, 20),
            Refrigeracion.ADIABATICA: TipoRefrigeracion(1.3, 0.01, 1.0, 0.05, 20),
            Refrigeracion.INMERSION: TipoRefrigeracion(1.1, 0.0, 0.0, 0.0, 50),
        },
        coste_mw_base_eur=10_000_000,
        factor_tier={Tier.I: 0.5, Tier.II: 0.75, Tier.III: 1.0, Tier.IV: 1.5},
        factor_pendiente=TramosFactor(desde=(0, 5, 10), factor=(1.0, 1.1, 1.2)),
        factor_sismico=TramosFactor(desde=(0.0, 0.04, 0.08), factor=(1.0, 1.5, 2.0)),
        factor_optimista=0.8,
        factor_pesimista=1.5,
        coste_posicion_eur=1_000_000,
        coste_linea_eur_km=100_000,
        sobrecoste_sin_400kv_eur=5_000_000,
        coste_distribucion_eur=2_000_000,
        rentabilidad_alquiler=0.1,
        coste_servidor_eur=10_000,
        coste_rack_eur=5_000,
        horas_equivalentes_fv=1000,
        capex_fv_eur_mwp=1_000_000,
        peajes_cargos_eur_mwh=10,
        precio_crisis_eur_mwh=200,
        factor_coste_empresa=1.5,
        precio_agua_eur_m3=2.0,
        factor_emision_nacional_t_mwh=0.2,
        renovable_nacional=0.5,
    )


@pytest.fixture
def supuestos() -> SupuestosCostes:
    return supuestos_redondos()


@pytest.fixture
def municipios() -> Callable[..., pd.DataFrame]:
    """Fábrica de indicadores: valores neutros (PUE nominal, sin pendiente ni sismo)."""

    def _crear(n: int = 1, **columnas: Any) -> pd.DataFrame:
        base: dict[str, Any] = {
            "grados_dia_refrigeracion": GDR_NEUTRO,
            "pendiente_media_pct": 0.0,
            "sismicidad_ab_g": 0.0,
            "dist_subestacion_220kv_km": 20.0,
            "dist_subestacion_400kv_km": 10.0,
            "precio_suelo_urbano_eur_m2": 100.0,
            "precio_agua_eur_m3": 2.0,
            "salario_medio_eur": 30_000.0,
            "pct_renovable": 0.5,
            "estres_hidrico_score": 2.0,
        }
        base.update(columnas)
        datos = {
            k: np.broadcast_to(np.asarray(v, dtype=float), (n,)).copy() for k, v in base.items()
        }
        datos["codigo_ine"] = np.array([f"{i:05d}" for i in range(n)])
        return pd.DataFrame(datos)

    return _crear


@pytest.fixture
def prevision() -> pd.DataFrame:
    """Previsión mensual sintética: 3 años (2027-2029), prediccion 50/60/70, ±10 €/MWh."""
    meses = pd.date_range("2027-01-01", periods=36, freq="MS")
    central = np.repeat([50.0, 60.0, 70.0], 12)
    return pd.DataFrame(
        {"mes": meses, "prediccion": central, "inferior": central - 10, "superior": central + 10}
    )
