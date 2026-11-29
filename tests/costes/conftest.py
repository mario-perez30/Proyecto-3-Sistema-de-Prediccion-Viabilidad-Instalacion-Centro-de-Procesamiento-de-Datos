"""Fixtures de M2: supuestos con números redondos para poder calcular a mano cada partida."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd.costes.parametros import SupuestosCostes, supuestos_desde_dict


def _v(valor: Any) -> dict[str, Any]:
    return {"valor": valor}


def config_redonda() -> dict[str, dict[str, Any]]:
    """Mismo esquema que `config/costes.yaml`, con valores pensados para el cálculo manual."""
    tipos = {
        "aire": dict(pue_base=1.5, pue_sens_c=0.01, wue_base=0.0, wue_sens_c=0.0),
        "evaporativa": dict(pue_base=1.2, pue_sens_c=0.01, wue_base=2.0, wue_sens_c=0.1),
        "adiabatica": dict(pue_base=1.3, pue_sens_c=0.01, wue_base=1.0, wue_sens_c=0.05),
        "inmersion": dict(pue_base=1.1, pue_sens_c=0.0, wue_base=0.0, wue_sens_c=0.0),
    }
    return {
        "general": {"horas_anio": _v(1000), "tasa_descuento": _v(0.10), "ipc_anual": _v(0.10)},
        "ratios": {
            "parcela_m2_por_mw": _v(1000),
            "edificio_m2_por_mw": _v(500),
            "kw_por_rack": _v({"aire": 10, "evaporativa": 20, "adiabatica": 20, "inmersion": 50}),
            "servidores_por_rack": _v(10),
            "fte_por_mw": _v(2.0),
            "fte_minimo": _v(3),
        },
        "refrigeracion": {
            "temperatura_referencia_c": _v(15),
            "pue_minimo": _v(1.05),
            "pue_maximo": _v(2.0),
            "tipos": _v(tipos),
        },
        "capex": {
            "coste_mw_base_eur": _v(10_000_000),
            "factor_tier": _v({"I": 0.5, "II": 0.75, "III": 1.0, "IV": 1.5}),
            "factor_pendiente": _v({"desde": [0, 5, 10], "factor": [1.0, 1.1, 1.2]}),
            "factor_sismico": _v({"desde": [0.0, 0.04, 0.08], "factor": [1.0, 1.5, 2.0]}),
            "factor_optimista": _v(0.8),
            "factor_pesimista": _v(1.5),
        },
        "conexion": {
            "coste_posicion_eur": _v(1_000_000),
            "coste_linea_eur_km": _v(100_000),
            "umbral_potencia_400kv_mw": _v(100),
            "radio_400kv_km": _v(40),
            "sobrecoste_sin_400kv_eur": _v(5_000_000),
            "potencia_distribucion_mw": _v(10),
            "coste_distribucion_eur": _v(2_000_000),
        },
        "suelo": {"factor_industrial": _v(0.5), "rentabilidad_alquiler": _v(0.1)},
        "equipos_ti": {"coste_servidor_eur": _v(10_000), "coste_rack_eur": _v(5_000)},
        "fotovoltaica": {"horas_equivalentes_h": _v(1000), "capex_eur_mwp": _v(1_000_000)},
        "energia": {
            "peajes_cargos_eur_mwh": _v(10),
            "precio_plano_eur_mwh": _v({"central": 50, "bajo": 40, "alto": 60}),
            "anio_inicio_plano": _v(2027),
            "anios_plano": _v(15),
            "precio_crisis_eur_mwh": _v(200),
            "anios_crisis": _v(2),
        },
        "opex": {
            "mantenimiento_pct_capex": _v(0.02),
            "otros_pct_capex": _v(0.01),
            "factor_coste_empresa": _v(1.5),
        },
        "emisiones": {
            "factor_nacional_t_mwh": _v(0.2),
            "pct_renovable_nacional": _v(50),
            "peso_local": _v(0.5),
        },
        "avisos": {
            "potencia_conexion_costosa_mw": _v(50),
            "distancia_conexion_costosa_km": _v(30),
            "estres_hidrico_riesgo": _v(4),
            "sismicidad_refuerzo_g": _v(0.16),
            "potencia_400kv_mw": _v(50),
            "distancia_400kv_km": _v(40),
        },
    }


@pytest.fixture
def config_cruda() -> dict[str, dict[str, Any]]:
    return config_redonda()


@pytest.fixture
def supuestos(config_cruda: dict[str, dict[str, Any]]) -> SupuestosCostes:
    return supuestos_desde_dict(config_cruda)


@pytest.fixture
def municipios() -> Callable[..., pd.DataFrame]:
    """Fábrica de indicadores: valores neutros (PUE 1,5 en aire, sin pendiente ni sismo)."""

    def _crear(n: int = 1, **columnas: Any) -> pd.DataFrame:
        base: dict[str, Any] = {
            "temp_media_anual": 15.0,
            "pendiente_media_pct": 0.0,
            "sismicidad_ab_g": 0.0,
            "dist_subestacion_220kv_km": 20.0,
            "dist_subestacion_400kv_km": 10.0,
            "precio_suelo_urbano_eur_m2": 100.0,
            "precio_agua_eur_m3": 2.0,
            "salario_medio_eur": 30_000.0,
            "pct_renovable": 50.0,
            "estres_hidrico_score": 2.0,
        }
        base.update(columnas)
        datos = {
            k: np.broadcast_to(np.asarray(v, dtype=float), (n,)).copy() for k, v in base.items()
        }
        datos["cod_ine"] = np.array([f"{i:05d}" for i in range(n)])
        return pd.DataFrame(datos)

    return _crear


@pytest.fixture
def prevision() -> pd.DataFrame:
    """Previsión sintética de M3: 3 años, central 50/60/70, bajo -10, alto +10 €/MWh."""
    central = np.array([50.0, 60.0, 70.0])
    return pd.DataFrame(
        {
            "anio": [2027, 2028, 2029],
            "precio_central_eur_mwh": central,
            "precio_bajo_eur_mwh": central - 10,
            "precio_alto_eur_mwh": central + 10,
        }
    )
