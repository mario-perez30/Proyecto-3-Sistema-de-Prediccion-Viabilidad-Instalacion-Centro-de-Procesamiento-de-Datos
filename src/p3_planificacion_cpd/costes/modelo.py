"""M2 · Modelo paramétrico de CAPEX y OPEX por municipio, vectorizado con numpy."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from p3_planificacion_cpd.costes import ajustes
from p3_planificacion_cpd.costes.parametros import (
    KW_POR_MW,
    ParametrosCPD,
    SupuestosCostes,
    derivar,
)
from p3_planificacion_cpd.costes.prevision import anios_de_la_serie, precios_por_escenario
from p3_planificacion_cpd.enums import Terreno

Vector = NDArray[np.float64]
Matriz = NDArray[np.float64]

MESES_ANIO = 12
COLUMNAS_INDICADORES = (
    "cod_ine",
    "temp_media_anual",
    "pendiente_media_pct",
    "sismicidad_ab_g",
    "dist_subestacion_220kv_km",
    "dist_subestacion_400kv_km",
    "precio_suelo_urbano_eur_m2",
    "precio_agua_eur_m3",
    "salario_medio_eur",
    "pct_renovable",
)
PARTIDAS_CAPEX = ("edificio", "conexion", "suelo", "ti", "fv")
PARTIDAS_OPEX = ("energia", "agua", "personal", "mantenimiento", "otros", "alquiler")


@dataclass(frozen=True)
class _Municipal:
    """Magnitudes por municipio que no dependen del escenario."""

    pue: Vector
    wue: Vector
    factor_obra: Vector  # pendiente * sísmico
    dist_220kv: Vector
    dist_400kv: Vector
    precio_suelo: Vector  # precio efectivo (urbano * factor industrial)
    precio_agua: Vector
    salario: Vector
    factor_emision: Vector


@dataclass(frozen=True)
class _Escenario:
    """CAPEX por partida (n,) y OPEX por partida y año (n, T) de un escenario."""

    capex: dict[str, Vector]
    opex: dict[str, Matriz]

    @property
    def capex_total(self) -> Vector:
        return sum(self.capex.values())  # type: ignore[return-value]

    @property
    def opex_total(self) -> Matriz:
        return sum(self.opex.values())  # type: ignore[return-value]


def _validar_indicadores(indicadores: pd.DataFrame) -> None:
    faltan = [c for c in COLUMNAS_INDICADORES if c not in indicadores.columns]
    if faltan:
        raise ValueError(f"A los indicadores les faltan columnas: {', '.join(faltan)}")
    con_nulos = [c for c in COLUMNAS_INDICADORES if c != "cod_ine" and indicadores[c].isna().any()]
    if con_nulos:
        raise ValueError(f"Valores nulos en los indicadores: {', '.join(con_nulos)}")


def _columna(indicadores: pd.DataFrame, nombre: str) -> Vector:
    return indicadores[nombre].to_numpy(dtype=float)


def _preparar_municipios(
    indicadores: pd.DataFrame, params: ParametrosCPD, supuestos: SupuestosCostes
) -> _Municipal:
    temperatura = _columna(indicadores, "temp_media_anual")
    return _Municipal(
        pue=ajustes.pue_real(temperatura, params.refrigeracion, supuestos, params.pue_objetivo),
        wue=ajustes.wue_real(temperatura, params.refrigeracion, supuestos),
        factor_obra=ajustes.factor_pendiente(
            _columna(indicadores, "pendiente_media_pct"), supuestos
        )
        * ajustes.factor_sismico(_columna(indicadores, "sismicidad_ab_g"), supuestos),
        dist_220kv=_columna(indicadores, "dist_subestacion_220kv_km"),
        dist_400kv=_columna(indicadores, "dist_subestacion_400kv_km"),
        precio_suelo=_columna(indicadores, "precio_suelo_urbano_eur_m2")
        * supuestos.factor_industrial,
        precio_agua=_columna(indicadores, "precio_agua_eur_m3"),
        salario=_columna(indicadores, "salario_medio_eur"),
        factor_emision=ajustes.factor_emisiones(_columna(indicadores, "pct_renovable"), supuestos),
    )


def _capex(
    params: ParametrosCPD, s: SupuestosCostes, m: _Municipal, factor_coste_mw: float
) -> dict[str, Vector]:
    """Partidas de CAPEX (€) de un escenario de coste por MW."""
    n = len(m.pue)
    derivados = derivar(params, s)
    edificio = (
        params.potencia_it_mw
        * s.coste_mw_base_eur
        * factor_coste_mw
        * s.factor_tier[params.tier]
        * m.factor_obra
    )
    if params.potencia_it_mw < s.potencia_distribucion_mw:
        # Potencia pequeña (D174): red de distribución, coste fijo sin depender de la distancia.
        conexion = np.full(n, s.coste_distribucion_eur)
    else:
        # Con potencia grande se espera conectar a 400 kV: si no hay una cerca, se suma una
        # subestación de transformación sobre la línea hasta la de >= 220 kV más próxima.
        sin_400kv = (params.potencia_it_mw >= s.umbral_potencia_400kv_mw) & (
            m.dist_400kv > s.radio_400kv_km
        )
        conexion = (
            s.coste_posicion_eur
            + m.dist_220kv * s.coste_linea_eur_km
            + sin_400kv * s.sobrecoste_sin_400kv_eur
        )
    compra = params.terreno is Terreno.COMPRA
    suelo = derivados.parcela_m2 * m.precio_suelo if compra else np.zeros(n)
    equipos = (
        derivados.servidores * s.coste_servidor_eur + derivados.racks * s.coste_rack_eur
        if params.incluir_equipos_ti
        else 0.0
    )
    return {
        "edificio": edificio,
        "conexion": conexion,
        "suelo": suelo,
        "ti": np.full(n, equipos),
        "fv": np.full(n, params.fv_mwp * s.capex_fv_eur_mwp),
    }


def _consumo_y_fv_mwh(
    params: ParametrosCPD, s: SupuestosCostes, m: _Municipal
) -> tuple[Vector, Vector]:
    """Consumo eléctrico total anual de la instalación y producción FV aprovechada (MWh)."""
    consumo = params.potencia_it_mw * params.uso * m.pue * s.horas_anio
    produccion = params.fv_mwp * s.horas_equivalentes_fv
    return consumo, np.minimum(produccion, consumo)


def _opex(
    params: ParametrosCPD,
    s: SupuestosCostes,
    m: _Municipal,
    capex: dict[str, Vector],
    precio: Vector,
) -> dict[str, Matriz]:
    """Partidas de OPEX (€) por municipio y año; `precio` en €/MWh con un valor por año."""
    n, anios = len(m.pue), len(precio)
    consumo, fv = _consumo_y_fv_mwh(params, s, m)
    columna = np.newaxis
    energia = consumo[:, columna] * (precio + s.peajes_cargos_eur_mwh) - fv[:, columna] * precio
    # MWh de TI * L/kWh = m³ (1.000 kWh/MWh dividido entre 1.000 L/m³)
    agua_m3 = params.potencia_it_mw * params.uso * s.horas_anio * m.wue
    capex_total = sum(capex.values())
    constantes = {
        "agua": agua_m3 * m.precio_agua,
        "personal": derivar(params, s).fte * m.salario * s.factor_coste_empresa,
        "mantenimiento": s.mantenimiento_pct_capex * capex["edificio"],
        "otros": s.otros_pct_capex * capex_total,
    }
    opex = {nombre: np.broadcast_to(v[:, columna], (n, anios)) for nombre, v in constantes.items()}
    alquiler_anio1 = derivar(params, s).parcela_m2 * m.precio_suelo * s.rentabilidad_alquiler
    subida_ipc = (1 + s.ipc_anual) ** np.arange(anios)
    alquila = params.terreno is Terreno.ALQUILER
    opex["alquiler"] = alquiler_anio1[:, columna] * subida_ipc * float(alquila)
    opex["energia"] = energia
    return {nombre: opex[nombre] for nombre in PARTIDAS_OPEX}


def _escenario(
    params: ParametrosCPD,
    s: SupuestosCostes,
    m: _Municipal,
    factor_coste_mw: float,
    precio: Vector,
) -> _Escenario:
    capex = _capex(params, s, m, factor_coste_mw)
    return _Escenario(capex=capex, opex=_opex(params, s, m, capex, precio))


def _precios(
    prevision: pd.DataFrame, params: ParametrosCPD, supuestos: SupuestosCostes
) -> dict[str, Vector]:
    """Precios por escenario de la vida útil, con el precio de crisis si está activado."""
    if params.escenario_crisis:
        return precios_por_escenario(
            prevision,
            params.vida_util_anios,
            supuestos.precio_plano.precio_crisis,
            supuestos.precio_plano.anios_crisis,
        )
    return precios_por_escenario(prevision, params.vida_util_anios)


def _payback(neto_anual: Matriz, capex: Vector) -> Vector:
    """Años hasta recuperar el CAPEX con el flujo neto anual, interpolando dentro del año.

    NaN si no se recupera durante la vida útil.
    """
    acumulado = np.cumsum(neto_anual, axis=1) - capex[:, np.newaxis]
    alcanzado = acumulado >= 0
    primero = np.argmax(alcanzado, axis=1)
    filas = np.arange(len(capex))
    previo = np.where(primero > 0, acumulado[filas, np.maximum(primero - 1, 0)], -capex)
    fraccion = -previo / (acumulado[filas, primero] - previo)
    return np.where(alcanzado.any(axis=1), primero + fraccion, np.nan)


def _roi_y_payback(
    params: ParametrosCPD, s: SupuestosCostes, central: _Escenario, coste_total: Vector
) -> dict[str, Vector]:
    """ROI = (ingresos de la vida útil - coste total) / CAPEX, y payback en años."""
    assert params.ingreso_eur_kw_mes is not None
    ingreso_anual = (
        params.potencia_it_mw * KW_POR_MW * params.ingreso_eur_kw_mes * MESES_ANIO * params.uso
    )
    capex = central.capex_total
    neto = ingreso_anual - central.opex_total
    return {
        "roi": (ingreso_anual * params.vida_util_anios - coste_total) / capex,
        "payback_anios": _payback(neto, capex),
    }


def calcular_costes(
    indicadores: pd.DataFrame,
    params: ParametrosCPD,
    supuestos: SupuestosCostes,
    prevision: pd.DataFrame,
) -> pd.DataFrame:
    """CAPEX, OPEX, coste de vida útil, rango, CO2 y (si hay ingreso) ROI por municipio.

    Una fila por fila de `indicadores`, en el mismo orden y con `cod_ine`. El escenario
    «bajo» usa el precio bajo de M3 y el coste/MW optimista; el «alto», el precio alto y
    el coste/MW pesimista. No modifica `indicadores`.
    """
    _validar_indicadores(indicadores)
    m = _preparar_municipios(indicadores, params, supuestos)
    precios = _precios(prevision, params, supuestos)
    escenarios = {
        "central": _escenario(params, supuestos, m, 1.0, precios["central"]),
        "bajo": _escenario(params, supuestos, m, supuestos.factor_optimista, precios["bajo"]),
        "alto": _escenario(params, supuestos, m, supuestos.factor_pesimista, precios["alto"]),
    }
    central = escenarios["central"]
    descuento = (1 + supuestos.tasa_descuento) ** -np.arange(1, params.vida_util_anios + 1)
    consumo, fv = _consumo_y_fv_mwh(params, supuestos, m)

    columnas: dict[str, object] = {"cod_ine": indicadores["cod_ine"].to_numpy()}
    columnas.update({f"capex_{p}": central.capex[p] for p in PARTIDAS_CAPEX})
    columnas["capex_total"] = central.capex_total
    columnas.update({f"opex_{p}": central.opex[p][:, 0] for p in PARTIDAS_OPEX})
    columnas["opex_anio1"] = central.opex_total[:, 0]
    totales = {}
    for nombre, esc in escenarios.items():
        sufijo = "" if nombre == "central" else f"_{nombre}"
        totales[nombre] = esc.capex_total + esc.opex_total.sum(axis=1)
        columnas[f"capex_total{sufijo}"] = esc.capex_total
        columnas[f"opex_anio1{sufijo}"] = esc.opex_total[:, 0]
        columnas[f"coste_total_vida_util{sufijo}"] = totales[nombre]
    columnas["coste_total_vida_util_descontado"] = central.capex_total + (
        central.opex_total @ descuento
    )
    columnas["pue_real"] = m.pue
    columnas["wue_l_kwh"] = m.wue
    columnas["factor_pendiente"] = ajustes.factor_pendiente(
        _columna(indicadores, "pendiente_media_pct"), supuestos
    )
    columnas["factor_sismico"] = ajustes.factor_sismico(
        _columna(indicadores, "sismicidad_ab_g"), supuestos
    )
    columnas["consumo_red_mwh_anio"] = consumo - fv
    columnas["co2_t_anio"] = (consumo - fv) * m.factor_emision
    if params.ingreso_eur_kw_mes is not None:
        columnas.update(_roi_y_payback(params, supuestos, central, totales["central"]))
    return pd.DataFrame(columnas)


def serie_opex(
    indicadores: pd.DataFrame,
    params: ParametrosCPD,
    supuestos: SupuestosCostes,
    prevision: pd.DataFrame,
) -> pd.DataFrame:
    """OPEX central año a año en formato largo: una fila por municipio y año.

    Columnas: `cod_ine`, `anio`, una por partida (`opex_<partida>`) y `opex_total`.
    """
    _validar_indicadores(indicadores)
    m = _preparar_municipios(indicadores, params, supuestos)
    anios = params.vida_util_anios
    precio = _precios(prevision, params, supuestos)["central"]
    esc = _escenario(params, supuestos, m, 1.0, precio)
    n = len(indicadores)
    tabla: dict[str, object] = {
        "cod_ine": np.repeat(indicadores["cod_ine"].to_numpy(), anios),
        "anio": np.tile(anios_de_la_serie(prevision, anios), n),
    }
    tabla.update({f"opex_{p}": esc.opex[p].ravel() for p in PARTIDAS_OPEX})
    tabla["opex_total"] = esc.opex_total.ravel()
    return pd.DataFrame(tabla)
