"""Ejecución de M2: un CPD de ejemplo por preset en todos los municipios, salidas y métricas."""

from __future__ import annotations

import dataclasses
import json
import logging
import warnings
from pathlib import Path
from typing import Any

import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.costes import figuras
from p3_planificacion_cpd.costes.avisos import avisos_encaje
from p3_planificacion_cpd.costes.modelo import (
    PARTIDAS_CAPEX,
    PARTIDAS_OPEX,
    calcular_costes,
    serie_opex,
)
from p3_planificacion_cpd.costes.parametros import (
    NOMBRE_CONFIG,
    ParametrosCPD,
    SupuestosCostes,
    cargar_supuestos,
    derivar,
)
from p3_planificacion_cpd.costes.prevision import cargar_prevision, ruta_prevision_por_defecto
from p3_planificacion_cpd.enums import PresetTamano

LOG = logging.getLogger(__name__)
EUR_POR_MEUR = 1e6
SEPARADOR_AVISOS = "; "


def dentro_de_rango(valor_eur: float, rango_meur: tuple[float, float]) -> bool:
    """True si `valor_eur` cae en el rango dado en millones de euros (extremos incluidos)."""
    return rango_meur[0] * EUR_POR_MEUR <= valor_eur <= rango_meur[1] * EUR_POR_MEUR


def calcular_preset(
    indicadores: pd.DataFrame,
    params: ParametrosCPD,
    supuestos: SupuestosCostes,
    prevision: pd.DataFrame,
    destino: Path | None,
    nombre: str,
) -> pd.DataFrame:
    """Calcula costes y avisos de un CPD; si `destino` no es None escribe tabla y serie OPEX."""
    tabla = calcular_costes(indicadores, params, supuestos, prevision)
    avisos = avisos_encaje(indicadores, params, supuestos)
    tabla["avisos"] = [SEPARADOR_AVISOS.join(a) for a in avisos]
    if destino is not None:
        salida = cargar_yaml(NOMBRE_CONFIG)["salida"]
        destino.mkdir(parents=True, exist_ok=True)
        tabla.to_parquet(destino / f"{salida['prefijo_gold']}{nombre}.parquet", index=False)
        serie = serie_opex(indicadores, params, supuestos, prevision)
        nombre_serie = f"{salida['prefijo_gold']}{nombre}{salida['sufijo_serie']}.parquet"
        serie.to_parquet(destino / nombre_serie, index=False)
    return tabla


def _estadisticos(serie: pd.Series) -> dict[str, float]:
    return {
        "minimo": float(serie.min()),
        "mediana": float(serie.median()),
        "maximo": float(serie.max()),
    }


def _extremo(tabla: pd.DataFrame, indicadores: pd.DataFrame, posicion: int) -> dict[str, Any]:
    fila = tabla.iloc[posicion]
    return {
        "cod_ine": str(fila["cod_ine"]),
        "nombre": str(indicadores["nombre"].iloc[posicion]),
        "capex_total": float(fila["capex_total"]),
        "opex_anio1": float(fila["opex_anio1"]),
    }


def resumir_preset(
    tabla: pd.DataFrame,
    indicadores: pd.DataFrame,
    params: ParametrosCPD,
    supuestos: SupuestosCostes,
) -> dict[str, Any]:
    """Estadísticos serializables de un preset: CAPEX, OPEX, extremos, desglose y avisos."""
    capex = tabla["capex_total"]
    resumen: dict[str, Any] = {
        "parametros": {
            k: str(v) if not isinstance(v, int | float | bool | type(None)) else v
            for k, v in dataclasses.asdict(params).items()
        },
        "derivados": dataclasses.asdict(derivar(params, supuestos)),
        "capex_total": _estadisticos(capex),
        "capex_total_bajo": _estadisticos(tabla["capex_total_bajo"]),
        "capex_total_alto": _estadisticos(tabla["capex_total_alto"]),
        "opex_anio1": _estadisticos(tabla["opex_anio1"]),
        "coste_total_vida_util": _estadisticos(tabla["coste_total_vida_util"]),
        "co2_t_anio": _estadisticos(tabla["co2_t_anio"]),
        "pue_real": _estadisticos(tabla["pue_real"]),
        "extremos": {
            "capex_minimo": _extremo(tabla, indicadores, int(capex.to_numpy().argmin())),
            "capex_maximo": _extremo(tabla, indicadores, int(capex.to_numpy().argmax())),
        },
        "desglose_capex_mediano": {p: float(tabla[f"capex_{p}"].median()) for p in PARTIDAS_CAPEX},
        "desglose_opex_anio1_mediano": {
            p: float(tabla[f"opex_{p}"].median()) for p in PARTIDAS_OPEX
        },
        "municipios_con_aviso": {
            texto: int(tabla["avisos"].str.contains(texto, regex=False).sum())
            for texto in sorted(
                {t for fila in tabla["avisos"] for t in fila.split(SEPARADOR_AVISOS) if t}
            )
        },
    }
    return resumen


def efecto_crisis(
    indicadores: pd.DataFrame,
    params: ParametrosCPD,
    supuestos: SupuestosCostes,
    prevision: pd.DataFrame,
) -> dict[str, float]:
    """OPEX del año 1 mediano sin y con el escenario de crisis (D175) y su incremento (%)."""
    normal = calcular_costes(indicadores, params.con(escenario_crisis=False), supuestos, prevision)
    crisis = calcular_costes(indicadores, params.con(escenario_crisis=True), supuestos, prevision)
    base = float(normal["opex_anio1"].median())
    estres = float(crisis["opex_anio1"].median())
    return {
        "precio_crisis_eur_mwh": supuestos.precio_plano.precio_crisis,
        "anios_crisis": supuestos.precio_plano.anios_crisis,
        "opex_anio1_mediano": base,
        "opex_anio1_crisis_mediano": estres,
        "incremento_pct": (estres / base - 1) * 100,
    }


def _escribir_json(contenido: dict[str, Any], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    """Calcula `data/gold/costes_<preset>.parquet` y `reports/metricas/m2_costes.json`."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = cargar_yaml(NOMBRE_CONFIG)
    salida = cfg["salida"]
    supuestos = cargar_supuestos()
    indicadores = pd.read_parquet(rutas.SILVER / salida["indicadores"])
    with warnings.catch_warnings(record=True) as avisos_carga:
        warnings.simplefilter("always")
        prevision = cargar_prevision(supuestos)
    usa_precio_plano = bool(avisos_carga)
    for aviso in avisos_carga:
        LOG.warning("%s", aviso.message)

    metricas: dict[str, Any] = {
        "modelo": "M2 CAPEX y OPEX paramétrico",
        "municipios": len(indicadores),
        "precio_electrico": "plano de config (falta M3)"
        if usa_precio_plano
        else str(ruta_prevision_por_defecto().name),
        "presets": {},
    }
    tablas: dict[str, pd.DataFrame] = {}
    for preset in PresetTamano:
        params = ParametrosCPD.desde_preset(preset)
        tabla = calcular_preset(indicadores, params, supuestos, prevision, rutas.GOLD, preset.value)
        tablas[preset.value] = tabla
        metricas["presets"][preset.value] = resumir_preset(tabla, indicadores, params, supuestos)
        metricas["presets"][preset.value]["efecto_crisis"] = efecto_crisis(
            indicadores, params, supuestos, prevision
        )
        LOG.info(
            "Preset %s: CAPEX mediano %.1f M€", preset.value, tabla["capex_total"].median() / 1e6
        )

    rango = tuple(salida["validacion_hyperscale_meur"])
    capex_h = metricas["presets"][PresetTamano.HYPERSCALE.value]["capex_total"]
    metricas["validacion_hyperscale"] = {
        "rango_plausible_meur": list(rango),
        "mediana_en_rango": dentro_de_rango(capex_h["mediana"], rango),
        "minimo_en_rango": dentro_de_rango(capex_h["minimo"], rango),
        "maximo_en_rango": dentro_de_rango(capex_h["maximo"], rango),
    }
    _escribir_json(metricas, rutas.RAIZ / salida["carpeta_metricas"] / salida["metricas"])
    potencias = {p.value: ParametrosCPD.desde_preset(p).potencia_it_mw for p in PresetTamano}
    figuras.dibujar(tablas, potencias, rutas.RAIZ / salida["figura"], rango)
    LOG.info("Métricas y figura escritas")
