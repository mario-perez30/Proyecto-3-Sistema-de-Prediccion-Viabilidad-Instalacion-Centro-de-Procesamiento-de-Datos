"""Ejecución de M2: un CPD de ejemplo por preset en todos los municipios, CSV y resumen.

Escribe en ``models/costes/``: un ``costes_<preset>.csv`` por preset (una fila por municipio,
importes redondeados al euro para que el fichero pese pocos MB) y ``resumen.json`` con
estadísticos, extremos, desglose, avisos y el efecto del escenario de crisis. La serie anual
completa de OPEX **no** se escribe (son ~8.000 municipios x vida útil filas por preset):
``serie_opex`` la calcula al vuelo en milisegundos.
"""

from __future__ import annotations

import dataclasses
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from cpd import config
from cpd.costes import incertidumbre
from cpd.costes.avisos import avisos_encaje
from cpd.costes.configuracion import ConfiguracionCPD, derivar
from cpd.costes.modelo import PARTIDAS_CAPEX, PARTIDAS_OPEX, calcular_costes
from cpd.costes.prevision import (
    ESCENARIOS,
    cargar_prevision,
    precios_por_escenario,
    ruta_prevision_por_defecto,
)
from cpd.costes.supuestos import SUPUESTOS, SupuestosCostes
from cpd.costes.tipos import PresetTamano

log = logging.getLogger(__name__)

CARPETA = "costes"
EUR_POR_MEUR = 1e6
SEPARADOR_AVISOS = "; "
PREFIJOS_EN_EUROS = ("capex_", "opex_", "coste_", "consumo_", "co2_")
DECIMALES_EUROS = 0
DECIMALES_RESTO = 4


@dataclass(frozen=True)
class ResumenCostes:
    """Cifras para imprimir en la CLI tras ejecutar M2."""

    carpeta: Path
    municipios: int
    presets: dict[str, dict[str, Any]]
    hyperscale_en_rango: bool


def dentro_de_rango(valor_eur: float, rango_meur: tuple[float, float]) -> bool:
    """True si ``valor_eur`` cae en el rango dado en millones de euros (extremos incluidos)."""
    return rango_meur[0] * EUR_POR_MEUR <= valor_eur <= rango_meur[1] * EUR_POR_MEUR


def calcular_preset(
    indicadores: pd.DataFrame,
    cfg: ConfiguracionCPD,
    prevision: pd.DataFrame,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> pd.DataFrame:
    """Costes de un CPD en todos los municipios, con la columna ``avisos`` (texto)."""
    tabla = calcular_costes(indicadores, cfg, prevision, supuestos)
    avisos = avisos_encaje(indicadores, cfg, supuestos)
    tabla["avisos"] = [SEPARADOR_AVISOS.join(a) for a in avisos]
    return tabla


def _estadisticos(serie: pd.Series) -> dict[str, float]:
    return {
        "minimo": float(serie.min()),
        "mediana": float(serie.median()),
        "maximo": float(serie.max()),
    }


def _extremo(tabla: pd.DataFrame, indicadores: pd.DataFrame, posicion: int) -> dict[str, Any]:
    fila = tabla.iloc[posicion]
    nombres = indicadores["nombre"] if "nombre" in indicadores else indicadores["codigo_ine"]
    return {
        "codigo_ine": str(fila["codigo_ine"]),
        "nombre": str(nombres.iloc[posicion]),
        "capex_total": float(fila["capex_total"]),
        "opex_anio1": float(fila["opex_anio1"]),
    }


def resumir_preset(
    tabla: pd.DataFrame,
    indicadores: pd.DataFrame,
    cfg: ConfiguracionCPD,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> dict[str, Any]:
    """Estadísticos serializables de un preset: CAPEX, OPEX, extremos, desglose y avisos."""
    capex = tabla["capex_total"]
    parametros = dataclasses.asdict(cfg.cpd)
    for campo in ("tier", "refrigeracion", "terreno"):
        parametros[campo] = str(getattr(cfg, campo))
    for campo in ("vida_util_anios", "fv_mwp", "ingreso_eur_kw_mes", "escenario_crisis"):
        parametros[campo] = getattr(cfg, campo)
    textos = {t for fila in tabla["avisos"] for t in fila.split(SEPARADOR_AVISOS) if t}
    return {
        "parametros": parametros,
        "derivados": dataclasses.asdict(derivar(cfg, supuestos)),
        "municipios_con_datos_completos": int(tabla["datos_completos"].sum()),
        "capex_total": _estadisticos(capex),
        "capex_total_bajo": _estadisticos(tabla["capex_total_bajo"]),
        "capex_total_alto": _estadisticos(tabla["capex_total_alto"]),
        "opex_anio1": _estadisticos(tabla["opex_anio1"]),
        "coste_total_vida_util": _estadisticos(tabla["coste_total_vida_util"]),
        "co2_t_anio": _estadisticos(tabla["co2_t_anio"]),
        "pue_real": _estadisticos(tabla["pue_real"]),
        "extremos": {
            "capex_minimo": _extremo(tabla, indicadores, int(capex.idxmin())),
            "capex_maximo": _extremo(tabla, indicadores, int(capex.idxmax())),
        },
        "desglose_capex_mediano": {p: float(tabla[f"capex_{p}"].median()) for p in PARTIDAS_CAPEX},
        "desglose_opex_anio1_mediano": {
            p: float(tabla[f"opex_{p}"].median()) for p in PARTIDAS_OPEX
        },
        "municipios_con_aviso": {
            texto: int(tabla["avisos"].str.contains(texto, regex=False).sum())
            for texto in sorted(textos)
        },
    }


def efecto_crisis(
    indicadores: pd.DataFrame,
    cfg: ConfiguracionCPD,
    prevision: pd.DataFrame,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> dict[str, float]:
    """OPEX del año 1 mediano sin y con el escenario de crisis y su incremento (%)."""
    normal = calcular_costes(indicadores, cfg.con(escenario_crisis=False), prevision, supuestos)
    crisis = calcular_costes(indicadores, cfg.con(escenario_crisis=True), prevision, supuestos)
    base = float(normal["opex_anio1"].median())
    estres = float(crisis["opex_anio1"].median())
    return {
        "precio_crisis_eur_mwh": supuestos.precio_crisis_eur_mwh,
        "anios_crisis": supuestos.anios_crisis,
        "opex_anio1_mediano": base,
        "opex_anio1_crisis_mediano": estres,
        "incremento_pct": (estres / base - 1) * 100,
    }


def _redondear(tabla: pd.DataFrame) -> pd.DataFrame:
    """Redondea importes al euro y el resto a 4 decimales para reducir el tamaño del CSV."""
    salida = tabla.copy()
    for columna in salida.select_dtypes("float").columns:
        decimales = DECIMALES_EUROS if columna.startswith(PREFIJOS_EN_EUROS) else DECIMALES_RESTO
        salida[columna] = salida[columna].round(decimales)
    return salida


def _descripcion_precio(prevision: pd.DataFrame, cfg: ConfiguracionCPD) -> dict[str, Any]:
    precios = precios_por_escenario(prevision, cfg.vida_util_anios)
    return {
        "fuente": f"models/precio/{ruta_prevision_por_defecto().name} (Mario)",
        "escenarios": {nombre: columna for nombre, columna in ESCENARIOS.items()},
        "meses": len(prevision),
        "primer_mes": str(prevision["mes"].min().date()),
        "ultimo_mes": str(prevision["mes"].max().date()),
        "mas_alla_de_la_prevision": "se mantiene el ultimo nivel anual",
        "precio_central_por_anio_eur_mwh": [round(float(p), 2) for p in precios["central"]],
    }


def _sensibilidad(
    indicadores: pd.DataFrame,
    cfg: ConfiguracionCPD,
    prevision: pd.DataFrame,
    supuestos: SupuestosCostes,
) -> list[dict[str, Any]]:
    """Tornado del coste de vida útil (mediana municipal, M€) con cada supuesto en su extremo."""
    tabla = incertidumbre.sensibilidad(indicadores, cfg, prevision, supuestos=supuestos)
    columnas = ["extremo_bajo", "central", "extremo_alto", "oscilacion"]
    tabla[columnas] = (tabla[columnas] / EUR_POR_MEUR).round(1)
    return tabla.rename(columns={c: f"{c}_meur" for c in columnas}).to_dict(orient="records")


def ejecutar(
    indicadores: pd.DataFrame,
    carpeta: Path | None = None,
    prevision: pd.DataFrame | None = None,
    supuestos: SupuestosCostes = SUPUESTOS,
) -> ResumenCostes:
    """Calcula los presets de ejemplo y escribe ``costes_<preset>.csv`` y ``resumen.json``.

    Args:
        indicadores: tabla por ``codigo_ine`` (ver ``modelo.COLUMNAS_INDICADORES``).
        carpeta: destino; por defecto ``models/costes``.
        prevision: previsión mensual de precio; por defecto la de ``models/precio``.
    """
    carpeta = carpeta or config.MODELS_DIR / CARPETA
    carpeta.mkdir(parents=True, exist_ok=True)
    prevision = prevision if prevision is not None else cargar_prevision()

    resumen: dict[str, Any] = {
        "modelo": "M2 CAPEX y OPEX paramétrico",
        "rango": (
            f"Percentiles 5 y 95 de {incertidumbre.SIMULACIONES} simulaciones de Monte Carlo "
            f"(semilla {incertidumbre.SEMILLA}) sobre los supuestos inciertos y el precio"
        ),
        "municipios": len(indicadores),
        "precio_electrico": None,
        "presets": {},
    }
    for preset in PresetTamano:
        cfg = ConfiguracionCPD.desde_preset(preset, supuestos)
        tabla = calcular_preset(indicadores, cfg, prevision, supuestos)
        _redondear(tabla).to_csv(carpeta / f"costes_{preset.value}.csv", index=False)
        datos = resumir_preset(tabla, indicadores, cfg, supuestos)
        datos["efecto_crisis"] = efecto_crisis(indicadores, cfg, prevision, supuestos)
        datos["sensibilidad_coste_vida_util"] = _sensibilidad(
            indicadores, cfg, prevision, supuestos
        )
        resumen["presets"][preset.value] = datos
        resumen["precio_electrico"] = _descripcion_precio(prevision, cfg)
        log.info(
            "Preset %s: CAPEX mediano %.1f M€", preset.value, tabla["capex_total"].median() / 1e6
        )

    capex_h = resumen["presets"][PresetTamano.HYPERSCALE.value]["capex_total"]
    rango = supuestos.rango_hyperscale_meur
    resumen["validacion_hyperscale"] = {
        "rango_plausible_meur": list(rango),
        "mediana_en_rango": dentro_de_rango(capex_h["mediana"], rango),
        "minimo_en_rango": dentro_de_rango(capex_h["minimo"], rango),
        "maximo_en_rango": dentro_de_rango(capex_h["maximo"], rango),
    }
    (carpeta / "resumen.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return ResumenCostes(
        carpeta=carpeta,
        municipios=len(indicadores),
        presets=resumen["presets"],
        hyperscale_en_rango=resumen["validacion_hyperscale"]["mediana_en_rango"],
    )
