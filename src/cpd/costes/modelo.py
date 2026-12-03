"""M2 · Modelo paramétrico de CAPEX y OPEX por municipio, vectorizado con numpy.

Entrada: un ``DataFrame`` de indicadores por ``codigo_ine`` (ver ``COLUMNAS_INDICADORES``), la
configuración del CPD y la previsión mensual de precio de Mario. Son funciones puras: no leen
ficheros ni modifican sus argumentos. Un municipio con algún dato ausente (NaN) que su CPD
necesite sale con NaN en las magnitudes afectadas y ``datos_completos = False``; no se imputa.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from cpd.costes import ajustes
from cpd.costes.configuracion import KW_POR_MW, ConfiguracionCPD, derivar
from cpd.costes.prevision import anios_de_la_serie, precios_por_escenario
from cpd.costes.supuestos import SUPUESTOS, SupuestosCostes
from cpd.costes.tipos import Terreno

Vector = NDArray[np.float64]
Matriz = NDArray[np.float64]

MESES_ANIO = 12
COLUMNAS_INDICADORES = (
    "codigo_ine",
    "grados_dia_refrigeracion",
    "pendiente_media_pct",
    "sismicidad_ab_g",
    "dist_subestacion_220kv_km",
    "dist_subestacion_400kv_km",
    "precio_suelo_urbano_eur_m2",
    "salario_medio_eur",
    "pct_renovable",
)
#: Opcional: precio del agua del municipio; si falta se usa el nacional de los supuestos.
COLUMNA_PRECIO_AGUA = "precio_agua_eur_m3"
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


def _columna(indicadores: pd.DataFrame, nombre: str) -> Vector:
    return indicadores[nombre].to_numpy(dtype=float)


def _producto_o_cero(cantidad: Vector, precio: Vector) -> Vector:
    """``cantidad * precio``, pero 0 si no hay cantidad aunque falte el precio (NaN * 0)."""
    return np.where(cantidad == 0, 0.0, cantidad * precio)


def _preparar_municipios(
    indicadores: pd.DataFrame, config: ConfiguracionCPD, supuestos: SupuestosCostes
) -> _Municipal:
    grados_dia = _columna(indicadores, "grados_dia_refrigeracion")
    n = len(indicadores)
    precio_agua = (
        _columna(indicadores, COLUMNA_PRECIO_AGUA)
        if COLUMNA_PRECIO_AGUA in indicadores.columns
        else np.full(n, supuestos.precio_agua_eur_m3)
    )
    return _Municipal(
        pue=ajustes.pue_real(grados_dia, config.refrigeracion, config.pue, supuestos),
        wue=ajustes.wue_real(grados_dia, config.refrigeracion, supuestos),
        factor_obra=ajustes.factor_pendiente(
            _columna(indicadores, "pendiente_media_pct"), supuestos
        )
        * ajustes.factor_sismico(_columna(indicadores, "sismicidad_ab_g"), supuestos),
        dist_220kv=_columna(indicadores, "dist_subestacion_220kv_km"),
        dist_400kv=_columna(indicadores, "dist_subestacion_400kv_km"),
        precio_suelo=_columna(indicadores, "precio_suelo_urbano_eur_m2")
        * supuestos.factor_industrial,
        precio_agua=precio_agua,
        salario=_columna(indicadores, "salario_medio_eur"),
        factor_emision=ajustes.factor_emisiones(_columna(indicadores, "pct_renovable"), supuestos),
    )


def _conexion(config: ConfiguracionCPD, s: SupuestosCostes, m: _Municipal) -> Vector:
    """CAPEX de la conexión eléctrica según la potencia y la distancia a las subestaciones."""
    n = len(m.pue)
    if config.potencia_it_mw < s.potencia_distribucion_mw:
        # Potencia pequeña: red de distribución, coste fijo sin depender de la distancia.
        return np.full(n, s.coste_distribucion_eur)
    # Con potencia grande se espera conectar a 400 kV: si no hay una cerca, se suma una
    # subestación de transformación sobre la línea hasta la de >= 220 kV más próxima.
    espera_400kv = config.potencia_it_mw >= s.umbral_potencia_400kv_mw
    sin_400kv = espera_400kv & (m.dist_400kv > s.radio_400kv_km)
    conexion = (
        s.coste_posicion_eur
        + m.dist_220kv * s.coste_linea_eur_km
        + sin_400kv * s.sobrecoste_sin_400kv_eur
    )
    return np.where(espera_400kv & np.isnan(m.dist_400kv), np.nan, conexion)


def _capex(
    config: ConfiguracionCPD, s: SupuestosCostes, m: _Municipal, factor_coste_mw: float
) -> dict[str, Vector]:
    """Partidas de CAPEX (€) de un escenario de coste por MW."""
    n = len(m.pue)
    derivados = derivar(config, s)
    edificio = (
        config.potencia_it_mw
        * s.coste_mw_base_eur
        * factor_coste_mw
        * s.factor_tier[config.tier]
        * m.factor_obra
    )
    compra = config.terreno is Terreno.COMPRA
    suelo = derivados.parcela_m2 * m.precio_suelo if compra else np.zeros(n)
    equipos = (
        derivados.servidores * s.coste_servidor_eur + derivados.racks * s.coste_rack_eur
        if config.incluir_equipos_ti
        else 0.0
    )
    return {
        "edificio": edificio,
        "conexion": _conexion(config, s, m),
        "suelo": suelo,
        "ti": np.full(n, equipos),
        "fv": np.full(n, config.fv_mwp * s.capex_fv_eur_mwp),
    }


def _consumo_y_fv_mwh(
    config: ConfiguracionCPD, s: SupuestosCostes, m: _Municipal
) -> tuple[Vector, Vector]:
    """Consumo eléctrico total anual de la instalación y producción FV aprovechada (MWh)."""
    consumo = config.potencia_it_mw * config.factor_carga * m.pue * s.horas_anio
    produccion = config.fv_mwp * s.horas_equivalentes_fv
    return consumo, np.minimum(produccion, consumo)


def _opex(
    config: ConfiguracionCPD,
    s: SupuestosCostes,
    m: _Municipal,
    capex: dict[str, Vector],
    precio: Vector,
) -> dict[str, Matriz]:
    """Partidas de OPEX (€) por municipio y año; ``precio`` en €/MWh con un valor por año."""
    n, anios = len(m.pue), len(precio)
    consumo, fv = _consumo_y_fv_mwh(config, s, m)
    columna = np.newaxis
    energia = consumo[:, columna] * (precio + s.peajes_cargos_eur_mwh) - fv[:, columna] * precio
    # MWh de TI * L/kWh = m³ (1.000 kWh/MWh dividido entre 1.000 L/m³)
    agua_m3 = config.potencia_it_mw * config.factor_carga * s.horas_anio * m.wue
    derivados = derivar(config, s)
    constantes = {
        "agua": _producto_o_cero(agua_m3, m.precio_agua),
        "personal": derivados.fte * m.salario * s.factor_coste_empresa,
        "mantenimiento": s.mantenimiento_pct_capex * capex["edificio"],
        "otros": s.otros_pct_capex * sum(capex.values()),
    }
    opex = {nombre: np.broadcast_to(v[:, columna], (n, anios)) for nombre, v in constantes.items()}
    if config.terreno is Terreno.ALQUILER:
        alquiler_anio1 = derivados.parcela_m2 * m.precio_suelo * s.rentabilidad_alquiler
        opex["alquiler"] = alquiler_anio1[:, columna] * (1 + s.ipc_anual) ** np.arange(anios)
    else:
        opex["alquiler"] = np.zeros((n, anios))
    opex["energia"] = energia
    return {nombre: opex[nombre] for nombre in PARTIDAS_OPEX}


def _escenario(
    config: ConfiguracionCPD,
    s: SupuestosCostes,
    m: _Municipal,
    factor_coste_mw: float,
    precio: Vector,
) -> _Escenario:
    capex = _capex(config, s, m, factor_coste_mw)
    return _Escenario(capex=capex, opex=_opex(config, s, m, capex, precio))


def _precios(
    prevision: pd.DataFrame, config: ConfiguracionCPD, supuestos: SupuestosCostes
) -> dict[str, Vector]:
    """Precios por escenario de la vida útil, con el precio de crisis si está activado."""
    if config.escenario_crisis:
        return precios_por_escenario(
            prevision,
            config.vida_util_anios,
            supuestos.precio_crisis_eur_mwh,
            supuestos.anios_crisis,
        )
    return precios_por_escenario(prevision, config.vida_util_anios)


def _payback(neto_anual: Matriz, capex: Vector) -> Vector:
    """Años hasta recuperar el CAPEX con el flujo neto anual, interpolando dentro del año.

    NaN si no se recupera durante la vida útil.
    """
    acumulado = np.cumsum(neto_anual, axis=1) - capex[:, np.newaxis]
    alcanzado = acumulado >= 0
    primero = np.argmax(alcanzado, axis=1)
    filas = np.arange(len(capex))
    previo = np.where(primero > 0, acumulado[filas, np.maximum(primero - 1, 0)], -capex)
    with np.errstate(divide="ignore", invalid="ignore"):
        fraccion = -previo / (acumulado[filas, primero] - previo)
    return np.where(alcanzado.any(axis=1), primero + fraccion, np.nan)


def _roi_y_payback(
    config: ConfiguracionCPD, central: _Escenario, coste_total: Vector
) -> dict[str, Vector]:
    """ROI = (ingresos de la vida útil - coste total) / CAPEX, y payback en años."""
    assert config.ingreso_eur_kw_mes is not None
    ingreso_anual = (
        config.potencia_it_mw
        * KW_POR_MW
        * config.ingreso_eur_kw_mes
        * MESES_ANIO
        * config.factor_carga
    )
    capex = central.capex_total
    neto = ingreso_anual - central.opex_total
    return {
        "roi": (ingreso_anual * config.vida_util_anios - coste_total) / capex,
        "payback_anios": _payback(neto, capex),
    }


def calcular_costes(
    indicadores: pd.DataFrame,
    config: ConfiguracionCPD,
    prevision: pd.DataFrame,
    supuestos: SupuestosCostes = SUPUESTOS,
    simulaciones: int | None = None,
) -> pd.DataFrame:
    """CAPEX, OPEX, coste de vida útil, rango, CO2 y (si hay ingreso) ROI por municipio.

    Una fila por fila de ``indicadores``, en el mismo orden y con ``codigo_ine``. El valor
    central usa los supuestos y el precio central. El rango («bajo» y «alto») son los
    **percentiles 5 y 95** de una simulación de Monte Carlo sobre los supuestos inciertos y la
    trayectoria del precio (``cpd.costes.incertidumbre``; ``simulaciones`` por defecto, 200,
    con semilla fija). No modifica ``indicadores``. ``datos_completos`` es False donde faltaba
    algún dato necesario (esas magnitudes salen NaN).
    """
    from cpd.costes import incertidumbre  # importación diferida: incertidumbre usa este módulo

    _validar_indicadores(indicadores)
    m = _preparar_municipios(indicadores, config, supuestos)
    precios = _precios(prevision, config, supuestos)
    central = _escenario(config, supuestos, m, 1.0, precios["central"])
    descuento = (1 + supuestos.tasa_descuento) ** -np.arange(1, config.vida_util_anios + 1)
    consumo, fv = _consumo_y_fv_mwh(config, supuestos, m)

    columnas: dict[str, object] = {"codigo_ine": indicadores["codigo_ine"].to_numpy()}
    columnas.update({f"capex_{p}": central.capex[p] for p in PARTIDAS_CAPEX})
    columnas["capex_total"] = central.capex_total
    columnas.update({f"opex_{p}": central.opex[p][:, 0] for p in PARTIDAS_OPEX})
    columnas["opex_anio1"] = central.opex_total[:, 0]
    totales = {"central": central.capex_total + central.opex_total.sum(axis=1)}
    columnas["coste_total_vida_util"] = totales["central"]
    rango = incertidumbre.percentiles(
        indicadores,
        config,
        prevision,
        simulaciones=simulaciones or incertidumbre.SIMULACIONES,
        supuestos=supuestos,
    )
    for magnitud in incertidumbre.MAGNITUDES:
        columnas[f"{magnitud}_bajo"] = rango[f"{magnitud}_p05"].to_numpy()
        columnas[f"{magnitud}_alto"] = rango[f"{magnitud}_p95"].to_numpy()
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
    if config.ingreso_eur_kw_mes is not None:
        columnas.update(_roi_y_payback(config, central, totales["central"]))
    columnas["datos_completos"] = np.isfinite(central.capex_total) & np.isfinite(
        central.opex_total[:, 0]
    )
    return pd.DataFrame(columnas)


def serie_opex(
    indicadores: pd.DataFrame,
    config: ConfiguracionCPD,
    prevision: pd.DataFrame,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> pd.DataFrame:
    """OPEX central año a año en formato largo: una fila por municipio y año de operación.

    Columnas: ``codigo_ine``, ``anio_operacion`` (1 a la vida útil), ``anio`` (natural en que
    empieza), una por partida (``opex_<partida>``) y ``opex_total``. Más allá del horizonte de
    la previsión el precio mantiene su último nivel anual.
    """
    _validar_indicadores(indicadores)
    m = _preparar_municipios(indicadores, config, supuestos)
    anios = config.vida_util_anios
    esc = _escenario(config, supuestos, m, 1.0, _precios(prevision, config, supuestos)["central"])
    n = len(indicadores)
    tabla: dict[str, object] = {
        "codigo_ine": np.repeat(indicadores["codigo_ine"].to_numpy(), anios),
        "anio_operacion": np.tile(np.arange(1, anios + 1), n),
        "anio": np.tile(anios_de_la_serie(prevision, anios), n),
    }
    tabla.update({f"opex_{p}": esc.opex[p].ravel() for p in PARTIDAS_OPEX})
    tabla["opex_total"] = esc.opex_total.ravel()
    return pd.DataFrame(tabla)
